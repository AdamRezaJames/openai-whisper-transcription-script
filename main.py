from torch import obj
import whisper
import json
import boto3
import os
from dotenv import load_dotenv
import pg8000
import tempfile
import requests

load_dotenv()

def main():
    
    s3 = boto3.resource('s3')
    s3_client = boto3.client('s3')
    
    model = whisper.load_model("medium")
    
    DB_HOST = os.getenv("DB_HOST")
    DB_NAME = os.getenv("DB_DATABASE")
    DB_USER = os.getenv("DB_USERNAME")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    DB_PORT = os.getenv("DB_PORT")
    
    singapore_bucket = s3.Bucket(os.getenv("BUCKET"))
    aws_transcribe_results_folder = singapore_bucket.objects.filter(Prefix=os.getenv("FOLDER"))

    # get vtt or json from aws_transcribe_results_folder
    transcribe_file_array = []
    for obj in aws_transcribe_results_folder:
        if not obj.key.endswith('/') and not obj.key.endswith('.temp') and not obj.key.endswith('.json'):
            transcribe_file_array.append(obj)
    
    # connect DB and get course slugs with videos
    try:
        connection = pg8000.connect(
            host=DB_HOST,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            port=DB_PORT
        )
           
        query = "SELECT DISTINCT c.slug FROM courses c JOIN course_sections cs ON cs.course_id = c.id JOIN course_materials cm ON cm.section_id = cs.id WHERE cm.type = 'video';"
        cursor = connection.cursor()
        cursor.execute(query)
        slugs = cursor.fetchall()

    except Exception as e:
        print("An error occurred while connecting to the database:", e)
    finally:
        if connection:
            connection.close()
    # close try
            
    # for each slugs
    nex = 0
    for slug in slugs:
        try:
            course_materials = []
            # get material per slug
            try:
                connection = pg8000.connect(
                    host=DB_HOST,
                    database=DB_NAME,
                    user=DB_USER,
                    password=DB_PASSWORD,
                    port=DB_PORT
                )
                
                mat = f"SELECT courses.id AS course_id, courses.title AS course_title, courses.description AS course_description, course_sections.id AS section_id, course_sections.title AS section_title, course_materials.id AS material_id, course_materials.title AS material_title, course_materials.type AS material_type, course_materials.content AS material_content, COALESCE(assets.id, assets2.id) AS asset_id, COALESCE(assets.name, assets2.name) AS asset_name, COALESCE(assets.file_name, assets2.file_name) AS asset_file_name, CONCAT('{os.getenv('FILE_DOMAIN')}', COALESCE(assets.path, assets2.path)) AS asset_url, COALESCE(assets.path, assets2.path) AS asset_path, COALESCE(assets.mime_type, assets2.mime_type) AS asset_mime_type FROM courses JOIN course_sections ON courses.id = course_sections.course_id AND course_sections.status = 1 JOIN course_materials ON course_sections.id = course_materials.section_id AND course_materials.visibility = 1 AND course_materials.type IN ('video') LEFT JOIN asset_relations ON asset_relations.model_type = 'App\\Models\\CourseMaterials' AND course_materials.id = asset_relations.model_id LEFT JOIN assets ON asset_relations.asset_id = assets.id LEFT JOIN assets assets2 ON assets2.model_type = 'App\\Models\\CourseMaterials' AND assets2.model_id = course_materials.id WHERE courses.slug = '{slug[0]}' AND asset_id IS NOT NULL ORDER BY courses.id"
                cursor = connection.cursor()
                cursor.execute(mat)
                course_materials = cursor.fetchall()
            except Exception as e:
                print("An error occurred while fetching course materials:", e)
                continue
            finally:
                if cursor:
                    cursor.close()
                if connection:
                    connection.close()
            # close try
            
            if not course_materials:
                print(f"No course materials found for slug: {slug[0]}")
                nex += 1
                continue
            
            # content
            print(f"Processing {len(course_materials)} materials for slug: {slug[0]}")
            for material in course_materials:     
                # for objects in the vtt folders, check if exists, if not then create, else continue
                vtt_exists = False
                for obj in transcribe_file_array:
                    if obj.key == f"{os.getenv('FOLDER')}asset-id-{material[9]}.vtt":
                        vtt_exists = True
                        print(f"MATCH, VTT already exists for asset-id-{material[9]}, skipping transcription...")
                        break
                    
                if vtt_exists:
                    continue
                else:
                    print(f"DOESNT EXIST, Transcribing video for asset-id-{material[9]}...")
                    old_md_file = singapore_bucket.objects.filter(Prefix=material[13])
                    
                    try:
                        video_obj_sum = next(iter(old_md_file))
                        print(f"Found file: {video_obj_sum.key}")
                    except StopIteration:
                        print(f"ERROR: No video file found for asset-id-{material[9]} with path: {material[13]}")
                        continue
                    
                    print("Saving Video to local...")
                    vid_url = f"{os.getenv('FILE_DOMAIN')}{material[13]}"

                    response = requests.get(vid_url, stream=True)
                    if response.status_code == 200:
                        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp_file:
                            for chunk in response.iter_content(chunk_size=8192):
                                tmp_file.write(chunk)
                            tmp_file.flush()
                    else:
                        print(f"ERROR: Failed to download video from {vid_url}")
                        continue

                    print("Transcribing video using OpenAI Whisper...")
                    result = model.transcribe(tmp_file.name, task="transcribe", language="id")
                    with open(f"transcribe_results/asset-id-{material[9]}.json", "w", encoding="utf-8") as f:
                        json.dump(result, f, ensure_ascii=False, indent=2)

                    # Save VTT
                    with open(f"transcribe_results/asset-id-{material[9]}.vtt", "w", encoding="utf-8") as f:
                        f.write("WEBVTT\n\n")
                        for i, segment in enumerate(result["segments"], start=1):
                            start = format_timestamp(segment["start"])
                            end = format_timestamp(segment["end"])
                            text = segment["text"].strip()
                            f.write(f"{i}\n{start} --> {end}\n{text}\n\n")
                    
                    os.remove(tmp_file.name)
                    print(f"Transcription done for asset-id-{material[9]}")
                    nex += 1
                    
            print(f"Transcribing {len(slugs)-nex} / {len(slugs)} Course")
        except Exception as e:
            print("An error occurred while doing action:", e)
            continue
        finally:
            if cursor:
                cursor.close()
                

def format_timestamp(seconds: float) -> str:
    millis = int(seconds * 1000)
    hours = millis // 3_600_000
    minutes = (millis % 3_600_000) // 60_000
    secs = (millis % 60_000) // 1000
    ms = millis % 1000
    return f"{hours:02}:{minutes:02}:{secs:02}.{ms:03}"

if __name__ == "__main__":
    main()