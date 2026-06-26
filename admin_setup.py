import tkinter as tk 
from tkinter import messagebox 
import pyodbc 
import hashlib 
import os 
from dotenv import load_dotenv 

load_dotenv ()

def get_db_connection ():
    conn_str =(
    r'DRIVER={ODBC Driver 17 for SQL Server};'
    rf'SERVER={os .getenv ("DB_SERVER",".\\SQLEXPRESS")};'
    rf'DATABASE={os .getenv ("DB_NAME","attendance_db")};'
    rf'UID={os .getenv ("DB_USER")};'
    rf'PWD={os .getenv ("DB_PASS")};'
    )
    return pyodbc .connect (conn_str )

def register_admin ():
    site_ip =ip_entry .get ().strip ()
    password =password_entry .get ().strip ()

    if not site_ip or not password :
        messagebox .showerror ("Error","Please enter both IP and Password.")
        return 

    hashed_pass =hashlib .sha256 (password .encode ()).hexdigest ()

    try :
        conn =get_db_connection ()
        cursor =conn .cursor ()


        cursor .execute ("SELECT id FROM admins WHERE site_ip = ?",(site_ip ,))
        row =cursor .fetchone ()

        if row :
            cursor .execute ("UPDATE admins SET password = ? WHERE site_ip = ?",(hashed_pass ,site_ip ))
            messagebox .showinfo ("Success",f"Updated password for existing IP: {site_ip }")
        else :
            cursor .execute ("INSERT INTO admins (site_ip, password) VALUES (?, ?)",(site_ip ,hashed_pass ))
            messagebox .showinfo ("Success",f"Successfully registered new IP: {site_ip }")

        conn .commit ()
        conn .close ()
    except Exception as e :
        messagebox .showerror ("Database Error",str (e ))

root =tk .Tk ()
root .title ("Admin Credential Setup")
root .geometry ("350x200")

tk .Label (root ,text ="Site IP (e.g., 127.0.0.1):").pack (pady =(20 ,0 ))
ip_entry =tk .Entry (root ,width =30 )
ip_entry .insert (0 ,"127.0.0.1")
ip_entry .pack (pady =5 )

tk .Label (root ,text ="New Admin Password:").pack ()
password_entry =tk .Entry (root ,width =30 ,show ="*")
password_entry .pack (pady =5 )

tk .Button (root ,text ="Register / Update",command =register_admin ,bg ="lightblue").pack (pady =15 )

root .mainloop ()
