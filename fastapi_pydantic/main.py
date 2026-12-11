from fastapi import FastAPI, HTTPException, Path ,Query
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

#Path parameter
@app.get("/student/{student_id}")
def get_id(student_id: str = Path(...,description="The id of student",examples=["S001"])):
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

#Query parameter : the filter comes after '?' our query is present there .
@app.get("/filter")
def filter_student(
    course: str = Query(
        None,
        description="Show all IDs with this course",
        examples=["Python"]
    )
):
    data = load_data()

    # Return all students if no course is provided
    if course is None:
        return data

    filtered = {}

    for student_id, info in data.items():
        if info["course"].lower() == course.lower():
            filtered[student_id] = info

    return filtered