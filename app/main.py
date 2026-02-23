
from fastapi import FastAPI
from app.controllers import users
from app.database import engine, Base
from app.middleware.auth_middleware import AuthMiddleware
from app.router import api_router

print("MAIN FILE LOADED")

Base.metadata.create_all(bind=engine)
app = FastAPI()
app.include_router(api_router)
app.add_middleware(AuthMiddleware)
@app.get("/")
def root():
    return {"message": "API is running"}




if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000)