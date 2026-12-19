"""wily-client — drive the wily desktop app from Python: proxies, profiles, launching browsers.

`Wily` talks to the app's local API over its Unix socket (macOS, Linux) or named pipe (Windows);
`RemoteBrowsers` starts browsers on the wily server with a workspace key, without the app.
"""

from wily_client.app_context.domains.value_objects.app import AuthStatus, DeviceCode, Health, User
from wily_client.client import Wily
from wily_client.common.domains.door import Door, DoorKind
from wily_client.common.domains.errors import (
    AuthRequiredError,
    ConflictError,
    DeniedError,
    LeaseRequiredError,
    LimitError,
    NetworkError,
    NotFoundError,
    UnavailableError,
    UnsupportedError,
    UsageError,
    WilyError,
)
from wily_client.profile_context.domains.constants.profile import ProfileOs, WebrtcMode
from wily_client.profile_context.domains.dto.profile import NetworkPolicy, ProfileChanges, ProfileDraft, ProfileFilter
from wily_client.profile_context.domains.entities.profile import Folder, Profile
from wily_client.profile_context.domains.value_objects.profile import Bookmark, DevTools, Launch, ProfileProxy, RunningBrowser
from wily_client.proxy_context.domains.constants.proxy import ProxyKind, ProxyProtocol
from wily_client.proxy_context.domains.dto.proxy import (
    ProxyChanges,
    ProxyDraft,
    ProxySessionRequest,
    ProxySurveyRequest,
    SessionControl,
    SurveyCredentials,
)
from wily_client.proxy_context.domains.entities.proxy import Proxy
from wily_client.proxy_context.domains.value_objects.proxy_check import ProxyCheck
from wily_client.proxy_context.domains.value_objects.proxy_diagnostics import (
    DiagnosticAttempt,
    DiagnosticLocation,
    DiagnosticPart,
    DiagnosticPhase,
    DiagnosticReport,
    DiagnosticSummary,
    DiagnosticTiming,
)
from wily_client.remote_browser_context.domains.constants.remote_browser import BrowserStatus, EndReason
from wily_client.remote_browser_context.domains.dto.remote_browser import BrowserRequest
from wily_client.remote_browser_context.domains.entities.remote_browser import RemoteBrowser
from wily_client.remote_browser_context.domains.value_objects.remote_browser import (
    BrowserPage,
    BrowsersUsage,
    Connection,
    Navigation,
    Viewport,
)
from wily_client.remote_browsers import RemoteBrowsers

__version__ = '0.1.0'

__all__ = [
    'AuthRequiredError',
    'AuthStatus',
    'Bookmark',
    'BrowserPage',
    'BrowserRequest',
    'BrowserStatus',
    'BrowsersUsage',
    'Connection',
    'EndReason',
    'LimitError',
    'Navigation',
    'RemoteBrowser',
    'RemoteBrowsers',
    'Viewport',
    'ConflictError',
    'DeniedError',
    'DevTools',
    'DeviceCode',
    'Door',
    'DoorKind',
    'Folder',
    'Health',
    'Launch',
    'LeaseRequiredError',
    'NetworkError',
    'NetworkPolicy',
    'NotFoundError',
    'Profile',
    'ProfileChanges',
    'ProfileDraft',
    'ProfileFilter',
    'ProfileOs',
    'Proxy',
    'ProxyChanges',
    'ProxyCheck',
    'DiagnosticPhase',
    'DiagnosticAttempt',
    'DiagnosticTiming',
    'DiagnosticLocation',
    'DiagnosticPart',
    'DiagnosticSummary',
    'DiagnosticReport',
    'ProxyDraft',
    'ProxyKind',
    'ProxyProtocol',
    'ProxySessionRequest',
    'ProxySurveyRequest',
    'SurveyCredentials',
    'SessionControl',
    'ProfileProxy',
    'RunningBrowser',
    'UnavailableError',
    'UnsupportedError',
    'UsageError',
    'User',
    'WebrtcMode',
    'Wily',
    'WilyError',
    '__version__',
]
