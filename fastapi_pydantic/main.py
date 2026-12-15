from pathlib import Path as FilePath

from fastapi import FastAPI, HTTPException, Path ,Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator, computed_field, Field, EmailStr
from typing import Optional
import json

app = FastAPI()
BASE_DIR = FilePath(__file__).resolve().parent
DATA_FILE = BASE_DIR / "students.json"

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"message": "FastAPI backend is running. Start the Streamlit frontend separately."}

def load_data():
    with open(DATA_FILE, "r") as file:return json.load(file)

def save_data(data):
     with open(DATA_FILE, "w") as file:
        json.dump(data, file, indent=4)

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

# http://127.0.0.1:8000/sort?sort_by=marks,age,name&order=asc,desc SORT 
SORT_FIELD = ["marks","age","name"]
SORT_ORDER = ["asc","desc"]

@app.get("/sort")
def sort_students(sort_by:str = Query(None,description="sort by marks,age,name",examples="marks"),
                  order:str = Query("asc",description="order by asc or desc",examples="desc")):
                ids = []

                if sort_by not in SORT_FIELD:
                    raise HTTPException(status_code=404,detail=f"Invalid sort_by {sort_by} it should be in {SORT_FIELD}")
                data = load_data()

                student = [] 
                for student_id,info in data.items():
                    info["id"] = student_id
                    student.append(info)        
                reverse = (order.lower()=="desc")
                sorted_list = sorted(student,key = lambda x:x[sort_by] , reverse = reverse)

                return sorted_list

"""
Paginates student records using page number and page size.
Example:
http://127.0.0.1:8000/paginate?page=1&limit=2
Args:
page (int): The target page number (1-indexed).
limit (int): Number of student records per page.
Index Calculation:
start = (page - 1) * limit
end = start + limit
"""

@app.get("/paginate")
def paginate_students(
    page: int = Query(1, description="Page number, starting at 1", ge=1),
    limit: int = Query(2, description="Number of records per page", ge=1, le=100)
):
    data = load_data()
    total_records = len(data)
    start = (page - 1) * limit
    end = start + limit

    student = []
    for student_id, info in data.items():
        info['id'] = student_id
        student.append(info)

    paginated_data = student[start:end]

    return {
        "page": page,
        "limit": limit,
        "total_records": total_records,
        "students": paginated_data
    }


"""
REQUEST BODY

POST -> data comes in the BODY (a JSON Object sent with the request)


When a function argument is a Pydantic Model, FastAPI reads it from the body
and validates automatically, Bad Data -> 422
"""

class Student(BaseModel):
    id: str = Field(..., min_length=1, max_length=20, description="Non-empty student ID")
    name:str = Field(...,description="Name of the student",min_length=2,max_length=100,example="Tanish Waghule")
    age:int = Field(...,description="Age of the student",ge=0,le=100,example=20)
    email:EmailStr = Field(...,description="Email of the student",example="tanish.wag@example.com")
    course:str = Field(...,description="Course of the student",min_length=2,max_length=100,example="Python")
    marks:int = Field(...,description="Marks of the student",ge=0,le=100,example=90) 

    @field_validator("id")
    @classmethod
    def id_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Student ID cannot be null or blank")
        return cleaned
    
    @field_validator("name")
    @classmethod
    def name_must_be_alphabetic(cls, value):
        if not value.replace(" ", "").isalpha():
            raise ValueError("Name must contain only alphabetic characters and spaces")
        return value.title()  # Capitalize the name

    @computed_field
    @property
    # On attribute access (student.grade): Python calls the getter (@property), which reads self.marks and 
    # evaluates the if / elif / else chain on the fly.
    # On serialization (student.model_dump(), student.model_dump_json(), FastAPI response): Pydantic v2 evaluates 
    # grade via @computed_field and includes 'grade': 'A' in the output (and in the generated JSON schema).
    def grade(self) -> str:
        if self.marks >= 90:
            return "A"
        elif self.marks >= 80:
            return "B"
        elif self.marks >= 70:
            return "C"
        elif self.marks >= 60:
            return "D"
        else:
            return "F"

@app.post("/create",status_code=201)
def create_student(student: Student):
     data = load_data()

     if student.id in data:
         raise HTTPException(status_code=400,detail=f"Student with ID {student.id} already exists!")
     data[student.id] = student.model_dump()  # Convert Pydantic model to dictionary
     save_data(data)
     return {"message": f"Student with ID {student.id} created successfully!"}


class StudentUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=50)
    age: Optional[int] = Field(None, gt=0, lt=100)
    course: Optional[str] = Field(None, max_length=50)
    marks: Optional[int] = Field(None, ge=0, le=100)
    email: Optional[EmailStr] = None


@app.put("/update/{student_id}")
def update_student(
    student_update: StudentUpdate,
    student_id: str = Path(..., description="The Id of the student", examples=["S001"]),
):
    data = load_data()

    if student_id not in data:
        raise HTTPException(
            status_code=404,
            detail=f"Student with Id '{student_id}' not found",
        )

    # STEP 1: Copy current record so failed validation does not mutate stored data
    existing = data[student_id].copy()

    # STEP 2: ONLY the fields the client actually sent
    update = student_update.model_dump(exclude_unset=True)

    # STEP 3: COPY the new value on top of the old one
    for key, value in update.items():
        existing[key] = value

    # STEP 4: Check the final student again
    student = Student(id=student_id, **existing)

    data[student_id] = student.model_dump(mode="json", exclude={"id", "grade"})
    save_data(data)

    return {"Message": "Student Updated Successfully", "student": student}


@app.delete("/delete/{student_id}")
def delete_student(
    student_id: str = Path(..., description="The Id of the student", examples=["S001"]),
):
    data = load_data()

    if student_id not in data:
        raise HTTPException(
            status_code=404,
            detail=f"Student with id '{student_id}' not found",
        )

    del data[student_id]
    save_data(data)

    return {"message": f"Student '{student_id}' deleted successfully"}
    

















