"""
Saved search tools for Splunk MCP server.

Provides comprehensive functionality for managing and executing Splunk saved searches
including listing, executing, creating, updating, and deleting saved searches.
"""

import asyncio
import time
from copy import copy
from typing import Any, Literal

from fastmcp import Context
from splunklib import client as spl_client

from mcp_server_for_splunk.core.base import BaseTool, ToolMetadata
from mcp_server_for_splunk.core.search_errors import SearchStage, search_error_fields
from mcp_server_for_splunk.core.security import QuerySecurityError, validate_search_query
from mcp_server_for_splunk.core.splunk_errors import safe_error_message
from mcp_server_for_splunk.core.splunk_job_results_page import (
    JOB_TTL_SECONDS,
    apply_job_ttl,
    fetch_job_results_page,
)
from mcp_server_for_splunk.core.splunk_job_wait import resolve_search_wait_seconds, wait_for_job
from mcp_server_for_splunk.core.splunk_web_urls import web_links_from_service
from mcp_server_for_splunk.core.utils import log_tool_execution, sanitize_search_query
from mcp_server_for_splunk.tools.search.saved_search_acl import (
    get_saved_search_acl,
    matches_app_owner,
)


def _find_saved_search(
    service: Any,
    name: str,
    app: str | None = None,
    owner: str | None = None,
) -> Any | None:
    original_namespace = getattr(service, "namespace", None)
    namespaces: list[Any | None] = []

    if app:
        namespaces.append(spl_client.namespace(app=app, owner=owner or "nobody", sharing="app"))
        if owner:
            namespaces.append(spl_client.namespace(app=app, owner=owner, sharing="user"))

    for try_owner in dict.fromkeys([owner, "admin", "nobody"]):
        if try_owner:
            namespaces.append(
                spl_client.namespace(
                    app=app or DEFAULT_SAVED_SEARCH_APP,
                    owner=try_owner,
                    sharing="user",
                )
            )
            namespaces.append(spl_client.namespace(owner=try_owner, sharing="user"))

    # Wildcard NS/-/- catches app-scoped searches missed by the default session NS.
    namespaces.extend(
        [
            spl_client.namespace(owner="-", app="-"),
            spl_client.namespace(sharing="global"),
            original_namespace,
            None,
        ]
    )

    seen: set[str] = set()
    try:
        for namespace in namespaces:
            key = repr(namespace)
            if key in seen:
                continue
            seen.add(key)

            if namespace is not None:
                service.namespace = namespace

            try:
                candidate = service.saved_searches[name]
                if matches_app_owner(get_saved_search_acl(candidate), app, owner):
                    return candidate
            except KeyError:
                # Direct lookup misses names outside the current namespace; keep scanning.
                pass

            for saved_search in service.saved_searches:
                if saved_search.name == name and matches_app_owner(
                    get_saved_search_acl(saved_search), app, owner
                ):
                    return saved_search
    finally:
        service.namespace = original_namespace

    return None


DEFAULT_SAVED_SEARCH_APP = "search"


def _namespace_for_saved_search_acl(acl: dict[str, Any]) -> Any:
    """Build a splunklib namespace from saved search ACL metadata."""
    app = acl.get("app") or DEFAULT_SAVED_SEARCH_APP
    owner = acl.get("owner") or "nobody"
    sharing = acl.get("sharing") or "app"
    return spl_client.namespace(app=app, owner=owner, sharing=sharing)


def _namespace_for_saved_search_create(
    *,
    app: str,
    owner: str,
    sharing: Literal["user", "app", "global"],
) -> Any:
    """Return a namespace where saved searches can be created and dispatched reliably."""
    if sharing == "global":
        return spl_client.namespace(app=app, owner="nobody", sharing="global")
    if sharing == "app":
        return spl_client.namespace(app=app, owner="nobody", sharing="app")
    return spl_client.namespace(app=app, owner=owner, sharing="user")


def _apply_saved_search_namespace(service: Any, saved_search: Any) -> Any:
    """Set service namespace to match a located saved search entity."""
    original_namespace = getattr(service, "namespace", None)
    acl = get_saved_search_acl(saved_search)
    if any(acl.get(key) for key in ("app", "owner", "sharing")):
        service.namespace = _namespace_for_saved_search_acl(acl)
    else:
        create_owner = getattr(service, "username", None) or "admin"
        service.namespace = spl_client.namespace(
            app=DEFAULT_SAVED_SEARCH_APP, owner=create_owner, sharing="user"
        )
    return original_namespace


class ExecuteSavedSearch(BaseTool):
    """
    Execute a saved search by name with optional parameter overrides.
    Supports both oneshot and job execution modes based on search complexity.
    """

    METADATA = ToolMetadata(
        name="execute_saved_search",
        description=(
            "Run a saved search by name with optional time overrides and mode selection. Use this to "
            "execute existing reports/automations quickly. Choose 'oneshot' for immediate results or "
            "'job' for progress tracking and large result sets.\\n\\n"
            "Outputs: first result page, paging fields, job_id, and Splunk Web job links. "
            "If has_more is true, call get_search_job_results with job_id and offset=next_offset.\\n"
            "Security: execution and results are constrained by the authenticated user's permissions."
        ),
        category="search",
        tags=["saved_searches", "execute", "search"],
        requires_connection=True,
    )

    async def execute(
        self,
        ctx: Context,
        name: str,
        earliest_time: str | None = None,
        latest_time: str | None = None,
        mode: Literal["oneshot", "job"] = "oneshot",
        max_results: int = 100,
        app: str | None = None,
        owner: str | None = None,
    ) -> dict[str, Any]:
        """
        Execute a saved search by name.

        Args:
            name: Name of the saved search to execute
            earliest_time: Override earliest time for search (optional)
            latest_time: Override latest time for search (optional)
            mode: Execution mode - 'oneshot' for immediate results or 'job' for progress tracking
            max_results: Maximum number of results to return (default: 100)
            app: Application context for the saved search (optional)
            owner: Owner context for the saved search (optional)

        Returns:
            Dict containing:
                - saved_search_name: Name of the executed saved search
                - results: List of search results
                - results_count: Number of results returned
                - execution_mode: Mode used for execution
                - job_id: Search job ID (if job mode)
                - duration: Execution time in seconds

        Example:
            execute_saved_search(
                name="Security Alerts",
                earliest_time="-1h",
                mode="job"
            )
        """
        log_tool_execution(
            "execute_saved_search", name=name, mode=mode, earliest_time=earliest_time
        )

        is_available, service, error_msg = await asyncio.to_thread(self.check_splunk_available, ctx)
        if not is_available:
            await ctx.error(f"Execute saved search failed: {error_msg}")
            return self.format_error_response(error_msg, saved_search_name=name)

        # Namespace lookup/dispatch must not mutate the shared startup Service.
        # Collections created from this context retain its request-local namespace.
        service = copy(service)
        service.namespace = copy(service.namespace)

        try:
            # Find the saved search
            await ctx.info(f"Looking for saved search: {name}")

            saved_search = await asyncio.to_thread(_find_saved_search, service, name, app, owner)

            if not saved_search:
                error_msg = f"Saved search '{name}' not found"
                if app or owner:
                    error_msg += f" (app: {app}, owner: {owner})"
                await ctx.error(error_msg)
                return self.format_error_response(error_msg, saved_search_name=name)

            original_namespace = _apply_saved_search_namespace(service, saved_search)
            try:
                try:
                    saved_search = await asyncio.to_thread(lambda: service.saved_searches[name])
                except KeyError:
                    return self.format_error_response(
                        f"Saved search '{name}' is not accessible in the expected namespace",
                        saved_search_name=name,
                    )

                # Check if saved search is disabled
                if self._convert_splunk_boolean(saved_search.content.get("disabled"), False):
                    error_msg = f"Saved search '{name}' is disabled"
                    await ctx.error(error_msg)
                    return self.format_error_response(error_msg, saved_search_name=name)

                # Prepare execution parameters
                dispatch_kwargs = {}

                # Use override times if provided, otherwise use saved search defaults
                if earliest_time is not None:
                    dispatch_kwargs["dispatch.earliest_time"] = earliest_time
                elif saved_search.content.get("dispatch.earliest_time"):
                    dispatch_kwargs["dispatch.earliest_time"] = saved_search.content.get(
                        "dispatch.earliest_time"
                    )

                if latest_time is not None:
                    dispatch_kwargs["dispatch.latest_time"] = latest_time
                elif saved_search.content.get("dispatch.latest_time"):
                    dispatch_kwargs["dispatch.latest_time"] = saved_search.content.get(
                        "dispatch.latest_time"
                    )

                await ctx.info(f"Executing saved search '{name}' in {mode} mode")
                start_time = time.time()

                if mode == "oneshot":
                    return await self._execute_oneshot(
                        ctx, saved_search, dispatch_kwargs, max_results, start_time
                    )
                return await self._execute_job(
                    ctx, saved_search, dispatch_kwargs, max_results, start_time
                )
            finally:
                service.namespace = original_namespace

        except Exception as e:
            self.logger.error(f"Failed to execute saved search '{name}': {str(e)}")
            await ctx.error(f"Failed to execute saved search '{name}': {str(e)}")
            return self.format_error_response(str(e), saved_search_name=name)

    async def _execute_oneshot(
        self, ctx: Context, saved_search, dispatch_kwargs: dict, max_results: int, start_time: float
    ) -> dict[str, Any]:
        return await self._execute_bounded(
            ctx, saved_search, dispatch_kwargs, max_results, start_time, "oneshot"
        )

    async def _execute_job(
        self, ctx: Context, saved_search, dispatch_kwargs: dict, max_results: int, start_time: float
    ) -> dict[str, Any]:
        return await self._execute_bounded(
            ctx, saved_search, dispatch_kwargs, max_results, start_time, "job"
        )

    async def _execute_bounded(
        self,
        ctx: Context,
        saved_search,
        dispatch_kwargs: dict,
        max_results: int,
        start_time: float,
        mode: str,
    ) -> dict[str, Any]:
        # Inspect the resolved, namespace-specific definition before dispatch.
        # Splunk still enforces the execution role and resolves the name at dispatch.
        query = saved_search.content.get("search")
        if not isinstance(query, str) or not query.strip():
            return self.format_error_response(
                "Saved search has no readable SPL",
                saved_search_name=saved_search.name,
                **search_error_fields(None, "pre_execution", error_code="invalid_saved_search"),
            )
        try:
            validate_search_query(query)
        except QuerySecurityError as exc:
            return self.format_error_response(
                str(exc),
                saved_search_name=saved_search.name,
                **search_error_fields(exc, "pre_execution", error_code="query_rejected"),
            )
        stage: SearchStage = "job_creation"
        job_id = None
        try:
            job = await asyncio.to_thread(saved_search.dispatch, **dispatch_kwargs)
            job_id = job.sid
            stage = "job_ttl"
            await asyncio.to_thread(apply_job_ttl, job, JOB_TTL_SECONDS)
            stage = "job_wait"
            snapshot = await wait_for_job(job, wait_seconds=resolve_search_wait_seconds())
            if snapshot.is_failed:
                return self.format_error_response(
                    "Saved search job failed",
                    saved_search_name=saved_search.name,
                    **search_error_fields(None, "job_wait", job_id, error_code="splunk_job_failed"),
                )
            if not snapshot.is_done:
                return self.format_success_response(
                    {
                        "saved_search_name": saved_search.name,
                        "execution_mode": mode,
                        "job_id": job.sid,
                        "is_done": False,
                        "results": [],
                        "results_count": 0,
                        "poll_with": "get_search_job_info",
                        "duration": round(time.time() - start_time, 3),
                    }
                )
            stage = "result_retrieval"
            return await self._paged_saved_search_response(
                ctx, saved_search, job, dispatch_kwargs, max_results, start_time, mode
            )
        except Exception as error:
            return self.format_error_response(
                safe_error_message(error),
                saved_search_name=saved_search.name,
                **search_error_fields(error, stage, job_id),
            )

    async def _paged_saved_search_response(
        self,
        ctx: Context,
        saved_search: Any,
        job: Any,
        dispatch_kwargs: dict,
        max_results: int,
        start_time: float,
        mode: str,
    ) -> dict[str, Any]:
        stats = job.content or {}
        page = await asyncio.to_thread(fetch_job_results_page, job, count=max_results, offset=0)
        client_config = await self.get_client_config_from_context(ctx)
        service = getattr(saved_search, "service", None) or getattr(job, "service", None)
        links = web_links_from_service(service, client_config) if service else None
        payload = {
            "saved_search_name": saved_search.name,
            "results": page.results,
            "results_count": page.paging["count"],
            "execution_mode": mode,
            "duration": round(time.time() - start_time, 3),
            "search_query": saved_search.content.get("search", ""),
            "dispatch_parameters": dispatch_kwargs,
            "scan_count": int(float(stats.get("scanCount", 0) or 0)),
            "event_count": int(float(stats.get("eventCount", 0) or 0)),
            "status": {
                "is_finalized": stats.get("isFinalized", "0") == "1",
                "is_failed": stats.get("isFailed", "0") == "1",
                "progress": 100,
            },
            **page.paging,
        }
        if links:
            payload.update(links.job_links(job.sid))
        else:
            payload["job_id"] = job.sid
        return self.format_success_response(payload)

    def _convert_splunk_boolean(self, value, default=False):
        """Convert Splunk boolean values to Python booleans"""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in ("1", "true", "yes", "on")
        if isinstance(value, int | float):
            return bool(value)
        return default


class CreateSavedSearch(BaseTool):
    """
    Create a new saved search with specified configuration.
    Supports scheduling, alerting, and sharing configuration.
    """

    METADATA = ToolMetadata(
        name="create_saved_search",
        description=(
            "Create a saved search (report/automation) with optional scheduling and sharing. Use this "
            "to persist useful SPL queries and optionally schedule them via cron.\\n\\n"
            "Outputs: creation status and the applied configuration.\\n"
            "Security: visibility and execution are constrained by permissions and chosen sharing level."
        ),
        category="search",
        tags=["saved_searches", "create", "management"],
        requires_connection=True,
    )

    async def execute(
        self,
        ctx: Context,
        name: str,
        search: str,
        description: str = "",
        earliest_time: str = "",
        latest_time: str = "",
        app: str | None = None,
        sharing: Literal["user", "app", "global"] = "user",
        is_scheduled: bool = False,
        cron_schedule: str = "",
        is_visible: bool = True,
    ) -> dict[str, Any]:
        """
        Create a new saved search.

        Args:
            name: Name for the new saved search (must be unique)
            search: The SPL search query to save
            description: Description of the saved search
            earliest_time: Default earliest time for the search
            latest_time: Default latest time for the search
            app: Application context (uses current app if not specified)
            sharing: Sharing level for the saved search
            is_scheduled: Whether to enable scheduling
            cron_schedule: Cron expression for scheduling (required if is_scheduled=True)
            is_visible: Whether the saved search is visible in the UI

        Returns:
            Dict containing:
                - name: Name of the created saved search
                - created: Whether creation was successful
                - configuration: Applied configuration

        Example:
            create_saved_search(
                name="Daily Error Count",
                search="index=main error | stats count",
                description="Count of daily errors",
                earliest_time="-24h@h",
                latest_time="@h",
                is_scheduled=True,
                cron_schedule="0 8 * * *"
            )
        """
        log_tool_execution("create_saved_search", name=name, search=search[:50] + "...")

        is_available, service, error_msg = self.check_splunk_available(ctx)
        if not is_available:
            await ctx.error(f"Create saved search failed: {error_msg}")
            return self.format_error_response(error_msg, name=name, created=False)

        try:
            # Validate inputs
            if not name.strip():
                return self.format_error_response(
                    "Saved search name cannot be empty", name=name, created=False
                )

            if not search.strip():
                return self.format_error_response(
                    "Search query cannot be empty", name=name, created=False
                )

            if is_scheduled and not cron_schedule.strip():
                return self.format_error_response(
                    "Cron schedule is required when is_scheduled=True", name=name, created=False
                )

            # Check if saved search already exists
            try:
                existing = service.saved_searches[name]
                if existing:
                    return self.format_error_response(
                        f"Saved search '{name}' already exists", name=name, created=False
                    )
            except KeyError:
                # This is expected - saved search doesn't exist yet
                pass

            # Sanitize search query
            search = sanitize_search_query(search)

            # Build configuration
            config = {
                "search": search,
                "description": description,
                "is_visible": "1" if is_visible else "0",
            }

            # Add time range if specified
            if earliest_time:
                config["dispatch.earliest_time"] = earliest_time
            if latest_time:
                config["dispatch.latest_time"] = latest_time

            # Add scheduling if enabled
            if is_scheduled:
                config["is_scheduled"] = "1"
                config["cron_schedule"] = cron_schedule
            else:
                config["is_scheduled"] = "0"

            await ctx.info(f"Creating saved search '{name}'")

            original_namespace = getattr(service, "namespace", None)
            create_owner = getattr(service, "username", None) or "admin"
            target_app = (app or DEFAULT_SAVED_SEARCH_APP).strip()
            try:
                service.namespace = _namespace_for_saved_search_create(
                    app=target_app,
                    owner=create_owner,
                    sharing=sharing,
                )
                service.saved_searches.create(name, **config)
            finally:
                service.namespace = original_namespace

            saved_search = _find_saved_search(
                service,
                name,
                app=target_app,
                owner=create_owner if sharing == "user" else None,
            )
            if not saved_search:
                return self.format_error_response(
                    f"Saved search '{name}' was submitted but is not accessible after creation",
                    name=name,
                    created=False,
                )

            return self.format_success_response(
                {
                    "name": name,
                    "created": True,
                    "configuration": {
                        "search": search,
                        "description": description,
                        "earliest_time": earliest_time,
                        "latest_time": latest_time,
                        "app": target_app,
                        "sharing": sharing,
                        "is_scheduled": is_scheduled,
                        "cron_schedule": cron_schedule if is_scheduled else "",
                        "is_visible": is_visible,
                    },
                    "created_at": time.time(),
                }
            )

        except Exception as e:
            self.logger.error(f"Failed to create saved search '{name}': {str(e)}")
            await ctx.error(f"Failed to create saved search '{name}': {str(e)}")
            return self.format_error_response(str(e), name=name, created=False)


class UpdateSavedSearch(BaseTool):
    """
    Update an existing saved search's configuration.
    Allows modification of search query, scheduling, and other properties.
    """

    METADATA = ToolMetadata(
        name="update_saved_search",
        description=(
            "Update an existing saved search's configuration including query, scheduling, "
            "and other properties. Allows selective modification of saved search parameters "
            "while preserving unchanged settings. Supports updating search logic, time ranges, "
            "scheduling configuration, and visibility settings for flexible search management.\\n\\n"
            "Args:\\n"
            "    name (str): Name of the saved search to update (required)\\n"
            "    search (str, optional): New SPL search query\\n"
            "    description (str, optional): New description text\\n"
            "    earliest_time (str, optional): New default earliest time "
            "(e.g., '-24h@h', '-7d', '2024-01-01T00:00:00')\\n"
            "    latest_time (str, optional): New default latest time "
            "(e.g., 'now', '@d', '2024-01-02T00:00:00')\\n"
            "    is_scheduled (bool, optional): Enable or disable scheduled execution\\n"
            "    cron_schedule (str, optional): New cron expression for scheduling\\n"
            "    is_visible (bool, optional): Show or hide in Splunk UI\\n"
            "    app (str, optional): Application context for saved search lookup\\n"
            "    owner (str, optional): Owner context for saved search lookup\\n\\n"
            "Response Format:\\n"
            "Returns dictionary with 'status', 'name', 'updated', 'changes_made', and 'updated_at' fields."
        ),
        category="search",
        tags=["saved_searches", "update", "management"],
        requires_connection=True,
    )

    async def execute(
        self,
        ctx: Context,
        name: str,
        search: str | None = None,
        description: str | None = None,
        earliest_time: str | None = None,
        latest_time: str | None = None,
        is_scheduled: bool | None = None,
        cron_schedule: str | None = None,
        is_visible: bool | None = None,
        app: str | None = None,
        owner: str | None = None,
    ) -> dict[str, Any]:
        """
        Update an existing saved search.

        Args:
            name: Name of the saved search to update
            search: New search query (optional)
            description: New description (optional)
            earliest_time: New earliest time (optional)
            latest_time: New latest time (optional)
            is_scheduled: Enable/disable scheduling (optional)
            cron_schedule: New cron schedule (optional)
            is_visible: Show/hide in UI (optional)
            app: Application context (optional)
            owner: Owner context (optional)

        Returns:
            Dict containing:
                - name: Name of the updated saved search
                - updated: Whether update was successful
                - changes_made: List of properties that were changed

        Example:
            update_saved_search(
                name="Daily Error Count",
                description="Updated: Count of daily errors with severity",
                search="index=main error | stats count by severity",
                is_scheduled=False
            )
        """
        log_tool_execution("update_saved_search", name=name)

        is_available, service, error_msg = self.check_splunk_available(ctx)
        if not is_available:
            await ctx.error(f"Update saved search failed: {error_msg}")
            return self.format_error_response(error_msg, name=name, updated=False)

        try:
            # Find the saved search
            await ctx.info(f"Looking for saved search to update: {name}")

            saved_search = _find_saved_search(service, name, app, owner)

            if not saved_search:
                error_msg = f"Saved search '{name}' not found"
                if app or owner:
                    error_msg += f" (app: {app}, owner: {owner})"
                await ctx.error(error_msg)
                return self.format_error_response(error_msg, name=name, updated=False)

            # Build update configuration
            update_config = {}
            changes_made = []

            if search is not None:
                search = sanitize_search_query(search)
                update_config["search"] = search
                changes_made.append("search")

            if description is not None:
                update_config["description"] = description
                changes_made.append("description")

            if earliest_time is not None:
                update_config["dispatch.earliest_time"] = earliest_time
                changes_made.append("earliest_time")

            if latest_time is not None:
                update_config["dispatch.latest_time"] = latest_time
                changes_made.append("latest_time")

            if is_scheduled is not None:
                update_config["is_scheduled"] = "1" if is_scheduled else "0"
                changes_made.append("is_scheduled")

            if cron_schedule is not None:
                if is_scheduled is not False:  # Only update if not explicitly disabled
                    update_config["cron_schedule"] = cron_schedule
                    changes_made.append("cron_schedule")

            if is_visible is not None:
                update_config["is_visible"] = "1" if is_visible else "0"
                changes_made.append("is_visible")

            if not update_config:
                return self.format_error_response(
                    "No update parameters provided", name=name, updated=False
                )

            # Validate scheduling configuration
            if "is_scheduled" in update_config and update_config["is_scheduled"] == "1":
                current_cron = saved_search.content.get("cron_schedule", "")
                new_cron = update_config.get("cron_schedule", current_cron)
                if not new_cron.strip():
                    return self.format_error_response(
                        "Cron schedule is required when enabling scheduling",
                        name=name,
                        updated=False,
                    )

            await ctx.info(f"Updating saved search '{name}' with changes: {changes_made}")

            original_namespace = _apply_saved_search_namespace(service, saved_search)
            try:
                saved_search = service.saved_searches[saved_search.name]
                saved_search.update(**update_config)
            finally:
                service.namespace = original_namespace

            return self.format_success_response(
                {
                    "name": name,
                    "updated": True,
                    "changes_made": changes_made,
                    "updated_at": time.time(),
                }
            )

        except Exception as e:
            self.logger.error(f"Failed to update saved search '{name}': {str(e)}")
            await ctx.error(f"Failed to update saved search '{name}': {str(e)}")
            return self.format_error_response(str(e), name=name, updated=False)


class DeleteSavedSearch(BaseTool):
    """
    Delete a saved search from Splunk.
    Requires confirmation and provides safety checks.
    """

    METADATA = ToolMetadata(
        name="delete_saved_search",
        description="Delete a saved search with confirmation and safety checks",
        category="search",
        tags=["saved_searches", "delete", "management"],
        requires_connection=True,
    )

    async def execute(
        self,
        ctx: Context,
        name: str,
        confirm: bool = False,
        app: str | None = None,
        owner: str | None = None,
    ) -> dict[str, Any]:
        """
        Delete a saved search.

        Args:
            name: Name of the saved search to delete
            confirm: Confirmation that deletion is intended (must be True)
            app: Application context (optional)
            owner: Owner context (optional)

        Returns:
            Dict containing:
                - name: Name of the saved search
                - deleted: Whether deletion was successful
                - was_scheduled: Whether the deleted search was scheduled

        Example:
            delete_saved_search(
                name="Old Test Search",
                confirm=True
            )
        """
        log_tool_execution("delete_saved_search", name=name, confirm=confirm)

        is_available, service, error_msg = self.check_splunk_available(ctx)
        if not is_available:
            await ctx.error(f"Delete saved search failed: {error_msg}")
            return self.format_error_response(error_msg, name=name, deleted=False)

        try:
            # Safety check - require explicit confirmation
            if not confirm:
                return self.format_error_response(
                    "Deletion requires explicit confirmation. Set confirm=True to proceed.",
                    name=name,
                    deleted=False,
                )

            # Find the saved search
            await ctx.info(f"Looking for saved search to delete: {name}")

            saved_search = _find_saved_search(service, name, app, owner)

            if not saved_search:
                error_msg = f"Saved search '{name}' not found"
                if app or owner:
                    error_msg += f" (app: {app}, owner: {owner})"
                await ctx.error(error_msg)
                return self.format_error_response(error_msg, name=name, deleted=False)

            # Get information before deletion
            was_scheduled = self._convert_splunk_boolean(
                saved_search.content.get("is_scheduled"), False
            )
            acl = get_saved_search_acl(saved_search)
            search_app = acl.get("app", "") or ""
            search_owner = acl.get("owner", "") or ""

            await ctx.info(
                f"Deleting saved search '{name}' (app: {search_app}, owner: {search_owner})"
            )

            original_namespace = _apply_saved_search_namespace(service, saved_search)
            try:
                saved_search = service.saved_searches[saved_search.name]
                saved_search.delete()
            finally:
                service.namespace = original_namespace

            return self.format_success_response(
                {
                    "name": name,
                    "deleted": True,
                    "was_scheduled": was_scheduled,
                    "app": search_app,
                    "owner": search_owner,
                    "deleted_at": time.time(),
                }
            )

        except Exception as e:
            self.logger.error(f"Failed to delete saved search '{name}': {str(e)}")
            await ctx.error(f"Failed to delete saved search '{name}': {str(e)}")
            return self.format_error_response(str(e), name=name, deleted=False)

    def _convert_splunk_boolean(self, value, default=False):
        """Convert Splunk boolean values to Python booleans"""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in ("1", "true", "yes", "on")
        if isinstance(value, int | float):
            return bool(value)
        return default


class GetSavedSearchDetails(BaseTool):
    """
    Get detailed information about a specific saved search.
    Returns comprehensive metadata including scheduling, alerting, and permissions.
    """

    METADATA = ToolMetadata(
        name="get_saved_search_details",
        description=(
            "Get comprehensive details about a specific saved search including configuration, "
            "metadata, scheduling, permissions, and alert actions. Returns detailed information "
            "about saved search properties, execution settings, and access control configuration. "
            "Essential for troubleshooting, auditing, and understanding saved search configurations.\\n\\n"
            "Args:\\n"
            "    name (str): Name of the saved search to inspect (required)\\n"
            "    app (str, optional): Application context for saved search lookup\\n"
            "    owner (str, optional): Owner context for saved search lookup\\n\\n"
            "Response Format:\\n"
            "Returns dictionary with 'status', 'name', 'details', and 'retrieved_at' fields. "
            "The 'details' field contains comprehensive nested information including:\\n"
            "- basic_info: Name, description, search query, visibility\\n"
            "- scheduling: Schedule configuration and timing\\n"
            "- dispatch: Time range and execution settings\\n"
            "- permissions: Access control and sharing settings\\n"
            "- actions: Email, script, and other alert actions\\n"
            "- alert: Alert conditions and suppression settings\\n"
            "- metadata: Creation timestamps and authorship"
        ),
        category="search",
        tags=["saved_searches", "details", "metadata"],
        requires_connection=True,
    )

    async def execute(
        self, ctx: Context, name: str, app: str | None = None, owner: str | None = None
    ) -> dict[str, Any]:
        """
        Get detailed information about a saved search.

        Args:
            name: Name of the saved search
            app: Application context (optional)
            owner: Owner context (optional)

        Returns:
            Dict containing comprehensive saved search details:
                - basic_info: Name, description, search query
                - scheduling: Schedule configuration and status
                - dispatch: Time range and execution settings
                - permissions: Access control and sharing
                - actions: Alert actions configuration
                - metadata: Creation and modification timestamps

        Example:
            get_saved_search_details(name="Security Alerts")
        """
        log_tool_execution("get_saved_search_details", name=name)

        is_available, service, error_msg = self.check_splunk_available(ctx)
        if not is_available:
            await ctx.error(f"Get saved search details failed: {error_msg}")
            return self.format_error_response(error_msg, name=name)

        try:
            # Find the saved search
            await ctx.info(f"Retrieving details for saved search: {name}")

            saved_search = _find_saved_search(service, name, app, owner)

            if not saved_search:
                error_msg = f"Saved search '{name}' not found"
                if app or owner:
                    error_msg += f" (app: {app}, owner: {owner})"
                await ctx.error(error_msg)
                return self.format_error_response(error_msg, name=name)

            content = saved_search.content
            acl = get_saved_search_acl(saved_search)
            perms = acl.get("perms") if isinstance(acl.get("perms"), dict) else {}

            # Build comprehensive details
            details = {
                "basic_info": {
                    "name": saved_search.name,
                    "search": content.get("search", ""),
                    "description": content.get("description", ""),
                    "qualified_search": content.get("qualifiedSearch", ""),
                    "disabled": self._convert_splunk_boolean(content.get("disabled"), False),
                    "is_visible": self._convert_splunk_boolean(content.get("is_visible"), True),
                },
                "scheduling": {
                    "is_scheduled": self._convert_splunk_boolean(
                        content.get("is_scheduled"), False
                    ),
                    "cron_schedule": content.get("cron_schedule", ""),
                    "next_scheduled_time": content.get("next_scheduled_time", ""),
                    "schedule_priority": content.get("schedule_priority", "default"),
                    "schedule_window": content.get("schedule_window", ""),
                },
                "dispatch": {
                    "earliest_time": content.get("dispatch.earliest_time", ""),
                    "latest_time": content.get("dispatch.latest_time", ""),
                    "index_earliest": content.get("dispatch.index_earliest", ""),
                    "index_latest": content.get("dispatch.index_latest", ""),
                    "max_count": content.get("dispatch.max_count", ""),
                    "max_time": content.get("dispatch.max_time", ""),
                    "spawn_process": self._convert_splunk_boolean(
                        content.get("dispatch.spawn_process"), True
                    ),
                    "time_format": content.get("dispatch.time_format", ""),
                },
                "permissions": {
                    "owner": acl.get("owner", ""),
                    "app": acl.get("app", ""),
                    "sharing": acl.get("sharing", ""),
                    "modifiable": acl.get("modifiable", ""),
                    "can_write": acl.get("can_write", ""),
                    "can_share_app": acl.get("can_share_app", ""),
                    "can_share_global": acl.get("can_share_global", ""),
                    "read_permissions": perms.get("read", []),
                    "write_permissions": perms.get("write", []),
                },
                "actions": {
                    "email": {
                        "enabled": self._convert_splunk_boolean(content.get("action.email"), False),
                        "to": content.get("action.email.to", ""),
                        "subject": content.get("action.email.subject", ""),
                        "message": content.get("action.email.message", ""),
                    },
                    "populate_lookup": {
                        "enabled": self._convert_splunk_boolean(
                            content.get("action.populate_lookup"), False
                        ),
                        "dest": content.get("action.populate_lookup.dest", ""),
                    },
                    "rss": {
                        "enabled": self._convert_splunk_boolean(content.get("action.rss"), False)
                    },
                    "script": {
                        "enabled": self._convert_splunk_boolean(
                            content.get("action.script"), False
                        ),
                        "filename": content.get("action.script.filename", ""),
                    },
                    "summary_index": {
                        "enabled": self._convert_splunk_boolean(
                            content.get("action.summary_index"), False
                        ),
                        "name": content.get("action.summary_index._name", ""),
                    },
                },
                "alert": {
                    "type": content.get("alert_type", ""),
                    "condition": content.get("alert.condition", ""),
                    "comparator": content.get("alert.comparator", ""),
                    "threshold": content.get("alert.threshold", ""),
                    "track": content.get("alert.track", ""),
                    "digest_mode": self._convert_splunk_boolean(
                        content.get("alert.digest_mode"), False
                    ),
                    "suppress": {
                        "enabled": self._convert_splunk_boolean(
                            content.get("alert.suppress"), False
                        ),
                        "period": content.get("alert.suppress.period", ""),
                        "fields": content.get("alert.suppress.fields", ""),
                    },
                },
                "metadata": {
                    "created": acl.get("created", ""),
                    "updated": content.get("updated", ""),
                    "author": acl.get("author", "") or acl.get("owner", ""),
                    "splunk_server": content.get("splunk_server", ""),
                    "version": acl.get("version", ""),
                },
            }

            return self.format_success_response(
                {"name": name, "details": details, "retrieved_at": time.time()}
            )

        except Exception as e:
            self.logger.error(f"Failed to get saved search details for '{name}': {str(e)}")
            await ctx.error(f"Failed to get saved search details for '{name}': {str(e)}")
            return self.format_error_response(str(e), name=name)

    def _convert_splunk_boolean(self, value, default=False):
        """Convert Splunk boolean values to Python booleans"""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in ("1", "true", "yes", "on")
        if isinstance(value, int | float):
            return bool(value)
        return default
