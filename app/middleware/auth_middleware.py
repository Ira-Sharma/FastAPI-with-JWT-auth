from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi.responses import JSONResponse
from jose import jwt, JWTError
from app.config import SECRET_KEY , ALGORITHM

class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        public_paths = ["/", "/openapi.json",
            "/api/users/login",
            "/docs",
            "/api/openai/ask",
            "/docs/oauth2-redirect",
            "/api/openai/chat",
            "/api/agent/summary",
            "/api/agent/keywords",
            "/api/agent/news/stream",
            "/api/agent/math",
            "/api/agent/smart/stream",
            "/api/agent/math/graph",
            "/api/users/"
            
        ]

        if any(request.url.path.startswith(path) for path in public_paths):
            return await call_next(request)

        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return JSONResponse(status_code=401, content={"detail": "Authorization header missing"})

        try:
            scheme, token = auth_header.split()
            if scheme.lower() != "bearer":
                return JSONResponse(status_code=401, content={"detail": "Invalid scheme"})

            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            request.state.user = payload

            # Print user ID for every request
            user_id = payload.get("sub")  # or "user_id" depending on your JWT
            print(f"User {user_id} made a request to {request.url.path}")

        except (JWTError, ValueError):
            return JSONResponse(status_code=401, content={"detail": "Invalid or expired token"})

        return await call_next(request)