class CameraServiceError(Exception):
    """Base exception for camera service errors."""


class CameraUnavailableError(CameraServiceError):
    """The camera device could not be opened."""


class CameraReadError(CameraServiceError):
    """The camera opened but frames could not be read."""


class CameraAlreadyRunningError(CameraServiceError):
    """A camera session is already active."""


class CameraNotRunningError(CameraServiceError):
    """No camera session is active."""
