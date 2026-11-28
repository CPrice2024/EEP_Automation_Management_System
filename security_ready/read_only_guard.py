"""Optional deployment hold guard: refuse HTTP writes globally. No identity claims."""
import os
from starlette.responses import JSONResponse
class EEPWriteHoldMiddleware:
    def __init__(self, app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope.get('type')=='http' and scope.get('method','GET').upper() not in {'GET','HEAD','OPTIONS'}:
            response=JSONResponse({'detail':'Writes disabled during EEP-SEMS security hardening'},status_code=403)
            return await response(scope,receive,send)
        await self.app(scope,receive,send)
