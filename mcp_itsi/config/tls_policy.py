"""Operator-controlled TLS verification policy for Splunk requests."""

from __future__ import annotations


class TLSVerificationPolicy:
    """Decide TLS verification from the operator setting and a request header.

    ``operator_verification_enabled``:

    * ``True``  -- operator pinned verification on; headers cannot disable it.
    * ``False`` -- operator turned it off (lab); a header may turn it back on.
    * ``None``  -- unset; verify by default; headers cannot disable verification.
    * ``False`` -- lab mode (``SPLUNK_VERIFY_SSL=false``); headers may re-enable
      or opt out per request.
    """

    _ENABLED_VALUES = frozenset({"1", "true", "yes", "y", "on"})
    _DISABLED_VALUES = frozenset({"0", "false", "no", "n", "off"})

    def __init__(self, operator_verification_enabled: bool | None) -> None:
        self._operator_verification_enabled = operator_verification_enabled

    def resolve(self, request_header: str | None) -> bool:
        """Return the effective TLS verification setting."""
        if self._operator_verification_enabled is True:
            return True
        default = self._operator_verification_enabled is None
        if request_header is None:
            return default
        value = request_header.strip().lower()
        if value in self._ENABLED_VALUES:
            return True
        if value in self._DISABLED_VALUES:
            if self._operator_verification_enabled is False:
                return False
            return True
        return default
