
from fastapi import FastAPI
from app.controllers import users
from app.database import engine, Base
from app.middleware.auth_middleware import AuthMiddleware
from app.router import api_router
from fastapi.middleware.cors import CORSMiddleware

print("MAIN FILE LOADED")

Base.metadata.create_all(bind=engine)
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.add_middleware(AuthMiddleware)
app.include_router(api_router)
@app.get("/")
def root():
    return {"message": "API is running"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000)