import cv2 
import numpy as np 
import pyodbc 
from datetime import datetime 
from insightface .app import FaceAnalysis 
import os 
from dotenv import load_dotenv 
import hashlib 

load_dotenv ()

conn_str =(
r'DRIVER={ODBC Driver 17 for SQL Server};'
rf'SERVER={os .getenv ("DB_SERVER",".\\SQLEXPRESS")};'
rf'DATABASE={os .getenv ("DB_NAME","attendance_db")};'
rf'UID={os .getenv ("DB_USER")};'
rf'PWD={os .getenv ("DB_PASS")};'
)

print ("Loading InsightFace model...")
app_face =FaceAnalysis (name ='buffalo_l')
app_face .prepare (ctx_id =0 ,det_size =(640 ,640 ))
print ("Model loaded successfully.")

def get_db_connection ():
    return pyodbc .connect (conn_str )

def extract_embedding (image_bytes ):
    nparr =np .frombuffer (image_bytes ,np .uint8 )
    img =cv2 .imdecode (nparr ,cv2 .IMREAD_COLOR )
    if img is None :return None 

    faces =app_face .get (img )
    if len (faces )==0 :return None 

    return faces [0 ].normed_embedding 

def process_registration (name :str ,images_bytes_list :list ,site_ip :str ):
    embeddings =[]
    for img_bytes in images_bytes_list :
        embedding =extract_embedding (img_bytes )
        if embedding is not None :
            embeddings .append (embedding )

    if not embeddings :
        return {"status":"failed","message":"No clear faces found in images."}

    enrollment_count =min (len (embeddings ),5 )
    avg_embedding =np .mean (embeddings ,axis =0 )
    master_vector =avg_embedding /np .linalg .norm (avg_embedding )
    vector_bytes =master_vector .astype (np .float32 ).tobytes ()

    try :
        conn =get_db_connection ()
        cursor =conn .cursor ()
        query ="""
            IF EXISTS (SELECT 1 FROM users WHERE name = ? AND site_ip = ?)
            BEGIN
                UPDATE users SET embedding = ?, enrollment_count = ? WHERE name = ? AND site_ip = ?
            END
            ELSE
            BEGIN
                INSERT INTO users (name, embedding, enrollment_count, site_ip) VALUES (?, ?, ?, ?)
            END
        """
        cursor .execute (query ,(name ,site_ip ,vector_bytes ,enrollment_count ,name ,site_ip ,name ,vector_bytes ,enrollment_count ,site_ip ))
        conn .commit ()
        return {"status":"success","message":f"Successfully registered {name } with {enrollment_count } photos!"}
    except Exception as e :
        return {"status":"error","message":f"Database error: {e }"}
    finally :
        if 'conn'in locals ():conn .close ()

def process_attendance (client_ip :str ,image_bytes :bytes ):
    incoming_embedding =extract_embedding (image_bytes )
    if incoming_embedding is None :
        return {"status":"failed","message":"No face detected."}

    best_match_name ="Unknown"
    highest_score =0.0 
    best_db_vector =None 
    best_match_count =0 
    similarity_threshold =0.60 

    try :
        conn =get_db_connection ()
        cursor =conn .cursor ()
        cursor .execute ("SELECT name, embedding, enrollment_count FROM users WHERE site_ip = ?",(client_ip ,))
        for row in cursor .fetchall ():
            db_name =row .name 
            db_vector =np .frombuffer (row .embedding ,dtype =np .float32 )
            db_count =row .enrollment_count if row .enrollment_count else 3 
            score =np .dot (incoming_embedding ,db_vector )
            if score >highest_score :
                highest_score =score 
                best_match_name =db_name 
                best_db_vector =db_vector 
                best_match_count =db_count 

        if highest_score >=similarity_threshold :
            now =datetime .now ()
            today_date =now .date ()
            time_str =now .strftime ('%I:%M %p')
            if highest_score >0.85 and best_match_count <20 :
                new_count =best_match_count +1 
                updated_embedding =((best_db_vector *best_match_count )+incoming_embedding )/new_count 
                updated_embedding =updated_embedding /np .linalg .norm (updated_embedding )
                vector_bytes =updated_embedding .astype (np .float32 ).tobytes ()

                cursor .execute (
                "UPDATE users SET embedding = ?, enrollment_count = ? WHERE name = ? AND site_ip = ?",
                (vector_bytes ,new_count ,best_match_name ,client_ip )
                )
                print (f"AI actively learned and improved profile for {best_match_name }. (Photos: {new_count }/20)")

            cursor .execute ("SELECT check_in FROM logs WHERE user_name = ? AND log_date = ?",(best_match_name ,today_date ))
            existing_log =cursor .fetchone ()

            if not existing_log :
                cursor .execute (
                "INSERT INTO logs (user_name, site_ip, log_date, check_in) VALUES (?, ?, ?, ?)",
                (best_match_name ,client_ip ,today_date ,now )
                )
                conn .commit ()
                print (f"CHECK-IN: {best_match_name } at {time_str }")
                return {"status":"success","user":best_match_name ,"action":"Check-In","time":time_str }

            else :
                check_in_time =existing_log .check_in 
                diff_minutes =(now -check_in_time ).total_seconds ()/60.0 

                if diff_minutes >=30 :
                    cursor .execute (
                    "UPDATE logs SET check_out = ? WHERE user_name = ? AND log_date = ?",
                    (now ,best_match_name ,today_date )
                    )
                    conn .commit ()
                    print (f"CHECK-OUT UPDATED: {best_match_name } at {time_str }")
                    return {"status":"success","user":best_match_name ,"action":"Check-Out","time":time_str }
                else :
                    print (f"IGNORED: {best_match_name } scanned again too soon.")
                    return {"status":"ignored","user":best_match_name ,"message":f"Wait 30 mins. Checked in at {check_in_time .strftime ('%I:%M %p')}"}

        else :
            return {"status":"failed","message":"Face not recognized."}

    except Exception as e :
        print (f"Database error: {e }")
        return {"status":"error","message":"Internal server error."}
    finally :
        if 'conn'in locals ():conn .close ()

def fetch_logs (site_ip =None ,user_name =None ):
    try :
        conn =get_db_connection ()
        cursor =conn .cursor ()

        where_clauses =[]
        params =[]
        if site_ip :
            where_clauses .append ("site_ip = ?")
            params .append (site_ip )
        if user_name :
            where_clauses .append ("user_name = ?")
            params .append (user_name )

        where_str =""
        if where_clauses :
            where_str ="WHERE "+" AND ".join (where_clauses )

        query =f"""
            SELECT 
                log_date as "Date", 
                user_name as "Name", 
                FORMAT(check_in, 'hh:mm tt') as "Check-In Time",
                ISNULL(FORMAT(check_out, 'hh:mm tt'), '--') as "Check-Out Time",
                site_ip as "Site IP"
            FROM logs 
            {where_str }
            ORDER BY log_date DESC, check_in DESC
        """
        cursor .execute (query ,tuple (params ))
        columns =[column [0 ]for column in cursor .description ]
        results =[dict (zip (columns ,row ))for row in cursor .fetchall ()]
        return {"logs":results }
    except Exception as e :
        return {"status":"error","message":str (e )}
    finally :
        if 'conn'in locals ():conn .close ()

def authenticate_admin (password :str ,site_ip :str ):
    hashed_input =hashlib .sha256 (password .encode ()).hexdigest ()
    DEFAULT_PASS ="admin123"

    try :
        conn =get_db_connection ()
        cursor =conn .cursor ()
        cursor .execute ("SELECT password FROM admins WHERE site_ip = ?",(site_ip ,))
        row =cursor .fetchone ()
        conn .close ()
        if row and row [0 ]:
            stored_hash =row [0 ]
            if hashed_input ==stored_hash :
                return {"status":"success","token":"admin-token-123"}
            else :
                return {"status":"failed","message":"Incorrect Password"}
        else :

            if password ==DEFAULT_PASS :
                return {"status":"success","token":"admin-token-123"}
            else :
                return {"status":"failed","message":"Incorrect Password (or Unregistered Site IP)"}
    except Exception as e :
        return {"status":"error","message":f"Database error: {str (e )}"}

def change_admin_password (site_ip :str ,old_pass :str ,new_pass :str ):
    auth_result =authenticate_admin (old_pass ,site_ip )
    if auth_result ["status"]!="success":
        return {"status":"failed","message":"Incorrect old password."}

    new_hash =hashlib .sha256 (new_pass .encode ()).hexdigest ()

    try :
        conn =get_db_connection ()
        cursor =conn .cursor ()
        cursor .execute ("UPDATE admins SET password = ? WHERE site_ip = ?",(new_hash ,site_ip ))
        if cursor .rowcount ==0 :
            cursor .execute ("INSERT INTO admins (site_ip, password) VALUES (?, ?)",(site_ip ,new_hash ))
        conn .commit ()
        conn .close ()
        return {"status":"success","message":"Password updated successfully in database."}
    except Exception as e :
        return {"status":"error","message":f"Database error: {str (e )}"}

def fetch_users (site_ip :str ):
    try :
        conn =get_db_connection ()
        cursor =conn .cursor ()
        cursor .execute ("SELECT name FROM users WHERE site_ip = ? ORDER BY name ASC",(site_ip ,))
        return {"status":"success","users":[row .name for row in cursor .fetchall ()]}
    except Exception as e :
        return {"status":"error","message":f"Database error: {e }"}
    finally :
        if 'conn'in locals ():conn .close ()

def update_user_profile (name :str ,images_bytes_list :list ,site_ip :str ):
    embeddings =[]
    for img_bytes in images_bytes_list :
        embedding =extract_embedding (img_bytes )
        if embedding is not None :
            embeddings .append (embedding )

    if not embeddings :
        return {"status":"failed","message":"No clear faces found in uploaded images."}

    new_avg_embedding =np .mean (embeddings ,axis =0 )
    added_count =len (embeddings )

    try :
        conn =get_db_connection ()
        cursor =conn .cursor ()
        cursor .execute ("SELECT embedding, enrollment_count FROM users WHERE name = ? AND site_ip = ?",(name ,site_ip ))
        user =cursor .fetchone ()
        if not user :
            return {"status":"failed","message":"User not found."}

        db_vector =np .frombuffer (user .embedding ,dtype =np .float32 )
        current_count =user .enrollment_count if user .enrollment_count else 0 
        combined_vector =((db_vector *current_count )+(new_avg_embedding *added_count ))/(current_count +added_count )
        combined_vector =combined_vector /np .linalg .norm (combined_vector )
        vector_bytes =combined_vector .astype (np .float32 ).tobytes ()
        final_count =min (current_count +added_count ,5 )
        cursor .execute (
        "UPDATE users SET embedding = ?, enrollment_count = ? WHERE name = ? AND site_ip = ?",
        (vector_bytes ,final_count ,name ,site_ip ))
        conn .commit ()
        return {"status":"success","message":f"Profile updated! (Weight reset to {final_count }/20)"}

    except Exception as e :
        return {"status":"error","message":f"Database error: {e }"}
    finally :
        if 'conn'in locals ():conn .close ()

def delete_user (name :str ,site_ip :str ):
    try :
        conn =get_db_connection ()
        cursor =conn .cursor ()
        cursor .execute ("DELETE FROM users WHERE name = ? AND site_ip = ?",(name ,site_ip ))
        conn .commit ()
        return {"status":"success","message":f"User {name } has been completely removed."}
    except Exception as e :
        return {"status":"error","message":f"Database error: {e }"}
    finally :
        if 'conn'in locals ():conn .close ()