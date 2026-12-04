"""File downloads that stop emitting bytes after authorization is lost."""
from fastapi.responses import FileResponse, Response


class DownloadAuthorizationLost(ConnectionError):
    """The response must be aborted because access ended during streaming."""


class _AuthorizationLostBeforeHeaders(Exception):
    pass


class AuthorizedFileResponse(FileResponse):
    def __init__(self, path, *, authorized, **kwargs):
        super().__init__(path, **kwargs)
        self.authorized=authorized

    async def __call__(self, scope, receive, send):
        # A server-side pathsend bypasses per-chunk authorization checks.
        scope=dict(scope)
        scope['extensions']={key:value for key,value in scope.get('extensions',{}).items()
                             if key!='http.response.pathsend'}
        started=False

        async def guarded_send(message):
            nonlocal started
            if message['type'] in ('http.response.start','http.response.body') and not self.authorized():
                if not started:
                    await Response(status_code=401)(scope,receive,send)
                    raise _AuthorizationLostBeforeHeaders
                # Headers and Content-Length are already sent. Propagate an
                # error so the server aborts the response instead of reporting
                # a truncated download as successful.
                raise DownloadAuthorizationLost('Download authorization ended')
            if message['type']=='http.response.start': started=True
            await send(message)

        try: await super().__call__(scope,receive,guarded_send)
        except _AuthorizationLostBeforeHeaders: pass
