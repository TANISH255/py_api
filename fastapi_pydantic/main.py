from fastapi import FastAPI 
import json

app = FastAPI()

@app.get("/")
def read_root():
    return {"Hello": "World"} 

def load_data():
    with open("students.json", "r") as file:return json.load(file)

@app.get("/students")
def get_students():
    return load_data()

@app.get("/student/{student_id}")
def get_id(student_id: str):
    data = load_data()

    student_id = student_id.lower()

    # Create a lowercase lookup map
    data_lower = {k.lower(): v for k, v in data.items()}

    if student_id not in data_lower:
        raise HTTPException(
            status_code=404,
            detail=f"Student: {student_id} not found!"
        )

    return data_lower[student_id]     