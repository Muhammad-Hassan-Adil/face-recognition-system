from typing import List, Optional
from fastapi import FastAPI, File, UploadFile, Request, Form
from fastapi.middleware.cors import CORSMiddleware
import utils
import uvicorn


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/verify_attendance")
async def verify(request: Request, file: UploadFile = File(...)):
    client_ip = request.client.host
    image_bytes = await file.read()
    
    return utils.process_attendance(client_ip, image_bytes)

@app.get("/logs")
def get_logs(site_ip: Optional[str] = None, user_name: Optional[str] = None):
    return utils.fetch_logs(site_ip, user_name)

@app.post("/change_password")
def change_password(site_ip: str = Form(...), old_password: str = Form(...), new_password: str = Form(...)):
    return utils.change_admin_password(site_ip, old_password, new_password)

@app.get("/users")
def get_users(site_ip: str):
    return utils.fetch_users(site_ip)

@app.post("/register")
async def register_user(name: str = Form(...), site_ip: str = Form(...), files: List[UploadFile] = File(...)):
    images_bytes = [await file.read() for file in files]
    return utils.process_registration(name, images_bytes, site_ip)

@app.post("/update")
async def update_user(name: str = Form(...), site_ip: str = Form(...), files: List[UploadFile] = File(...)):
    images_bytes = [await file.read() for file in files]
    return utils.update_user_profile(name, images_bytes, site_ip)

@app.post("/delete")
def delete_user(name: str = Form(...), site_ip: str = Form(...)):
    return utils.delete_user(name, site_ip)

@app.post("/login")
def login(password: str = Form(...), site_ip: str = Form(...)):
    return utils.authenticate_admin(password, site_ip)

@app.get("/my_ip")
def get_my_ip(request: Request):
    return {"ip": request.client.host}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)