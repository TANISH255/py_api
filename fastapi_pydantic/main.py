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