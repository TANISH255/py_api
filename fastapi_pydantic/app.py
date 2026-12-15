import os
from math import ceil
from typing import Any, Optional

import requests
import streamlit as st


st.set_page_config(
    page_title="Classroom | Students",
    layout="wide",
    initial_sidebar_state="collapsed",
)
api_base_url = os.getenv("FASTAPI_URL", "http://127.0.0.1:8000").strip().rstrip("/")


class APIError(Exception):
    pass


def api_request(
    method: str,
    path: str,
    *,
    params: Optional[dict[str, Any]] = None,
    payload: Optional[dict[str, Any]] = None,
) -> Any:
    try:
        response = requests.request(
            method,
            f"{api_base_url}{path}",
            params=params,
            json=payload,
            timeout=10,
        )
    except requests.RequestException as error:
        raise APIError(f"Could not connect to FastAPI at {api_base_url}: {error}") from error

    try:
        data = response.json()
    except ValueError as error:
        if response.ok:
            raise APIError("FastAPI returned a response that was not valid JSON.") from error
        data = response.text

    if not response.ok:
        detail = data.get("detail", data) if isinstance(data, dict) else data
        if isinstance(detail, list):
            detail = "; ".join(
                f"{item.get('loc', ['field'])[-1]}: {item.get('msg', 'Invalid value')}"
                for item in detail
            )
        raise APIError(str(detail))

    return data


def grade_for(marks: int) -> str:
    if marks >= 90:
        return "A"
    if marks >= 80:
        return "B"
    if marks >= 70:
        return "C"
    if marks >= 60:
        return "D"
    return "F"


def normalize_students(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, dict):
        records = [{**student, "id": student_id} for student_id, student in data.items()]
    elif isinstance(data, list):
        records = data
    else:
        raise APIError("FastAPI returned an unexpected student list.")

    normalized = []
    for student in records:
        if not isinstance(student, dict) or "id" not in student:
            raise APIError("FastAPI returned a student without an ID.")
        record = dict(student)
        record["age"] = int(record["age"])
        record["marks"] = int(record["marks"])
        record["grade"] = record.get("grade") or grade_for(record["marks"])
        normalized.append(record)
    return normalized


def student_table(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "ID": student["id"],
            "Name": student["name"],
            "Email": student.get("email", ""),
            "Course": student["course"],
            "Age": student["age"],
            "Marks": student["marks"],
            "Grade": student["grade"],
        }
        for student in records
    ]


if not api_base_url:
    st.error("Enter the FastAPI backend URL in the sidebar.")
    st.stop()

try:
    all_students = normalize_students(api_request("GET", "/students"))
except APIError as error:
    st.error(str(error))
    st.info("Start the backend with `uvicorn fastapi_pydantic.main:app --reload`.")
    st.stop()

st.title("Student dashboard")
st.caption("Manage student records connected to your FastAPI backend.")

total = len(all_students)
average = round(sum(student["marks"] for student in all_students) / total) if total else 0
course_count = len({student["course"].casefold() for student in all_students})
top_performers = sum(student["marks"] >= 90 for student in all_students)

metric_columns = st.columns(4)
metric_columns[0].metric("Students", total)
metric_columns[1].metric("Average score", f"{average}%")
metric_columns[2].metric("Courses", course_count)
metric_columns[3].metric("Top performers", top_performers)

roster_tab, add_tab, edit_tab, delete_tab = st.tabs(
    ["Roster", "Add student", "Edit student", "Delete student"]
)

with roster_tab:
    st.subheader("Student roster")
    control_columns = st.columns([2, 2, 2, 1])
    search = control_columns[0].text_input("Search by ID, name, email, or course")
    courses = sorted({student["course"] for student in all_students}, key=str.casefold)
    selected_course = control_columns[1].selectbox("Course", ["All courses", *courses])
    sort_options = {
        "Default order": None,
        "Name A-Z": ("name", "asc"),
        "Name Z-A": ("name", "desc"),
        "Highest score": ("marks", "desc"),
        "Lowest score": ("marks", "asc"),
        "Youngest first": ("age", "asc"),
        "Oldest first": ("age", "desc"),
    }
    selected_sort = control_columns[2].selectbox("Sort by", list(sort_options))
    page_size = control_columns[3].selectbox("Rows", [5, 10, 25, 50], index=0)

    use_server_pagination = (
        selected_course == "All courses" and not search and sort_options[selected_sort] is None
    )

    try:
        if use_server_pagination:
            page_count = max(1, ceil(total / page_size))
            page = st.selectbox("Page", range(1, page_count + 1), key="roster_page")
            page_data = api_request(
                "GET",
                "/paginate",
                params={"page": page, "limit": page_size},
            )
            visible_students = normalize_students(page_data["students"])
            st.caption(f"Showing page {page} of {page_count} ({page_data['total_records']} students)")
        else:
            if selected_course == "All courses":
                filtered_students = all_students
            else:
                filtered_students = normalize_students(
                    api_request("GET", "/filter", params={"course": selected_course})
                )

            sort_choice = sort_options[selected_sort]
            if sort_choice:
                sort_field, sort_order = sort_choice
                sorted_students = normalize_students(
                    api_request(
                        "GET",
                        "/sort",
                        params={"sort_by": sort_field, "order": sort_order},
                    )
                )
                if selected_course != "All courses":
                    matching_ids = {student["id"].casefold() for student in filtered_students}
                    filtered_students = [
                        student for student in sorted_students
                        if student["id"].casefold() in matching_ids
                    ]
                else:
                    filtered_students = sorted_students

            query = search.strip().casefold()
            visible_students = [
                student for student in filtered_students
                if not query or any(
                    query in str(student.get(field, "")).casefold()
                    for field in ("id", "name", "email", "course")
                )
            ]
            page_count = max(1, ceil(len(visible_students) / page_size))
            page = st.selectbox("Page", range(1, page_count + 1), key="filtered_roster_page")
            start = (page - 1) * page_size
            visible_students = visible_students[start:start + page_size]
            st.caption(f"Showing page {page} of {page_count} ({len(visible_students)} on this page)")

        if visible_students:
            st.dataframe(student_table(visible_students), width="stretch", hide_index=True)
        else:
            st.info("No students match these filters.")
    except (APIError, KeyError) as error:
        st.error(f"Could not load the roster: {error}")

with add_tab:
    st.subheader("Add a student")
    with st.form("add_student_form", clear_on_submit=True):
        student_id = st.text_input("Student ID", placeholder="S008")
        name = st.text_input("Full name")
        email = st.text_input("Email")
        course = st.text_input("Course")
        age = st.number_input("Age", min_value=0, max_value=100, value=18, step=1)
        marks = st.number_input("Marks", min_value=0, max_value=100, value=0, step=1)
        submitted = st.form_submit_button("Add student", type="primary")

    if submitted:
        clean_id = student_id.strip()
        if not clean_id:
            st.toast("Student ID cannot be blank!", icon="⚠️")
            st.error("Student ID is required and cannot be null or blank.")
            st.stop()

        payload = {
            "id": clean_id,
            "name": name.strip(),
            "email": email.strip(),
            "course": course.strip(),
            "age": age,
            "marks": marks,
        }
        try:
            result = api_request("POST", "/create", payload=payload)
        except APIError as error:
            st.toast(str(error), icon="❌")
            st.error(str(error))
        else:
            st.toast(result.get("message", "Student added!"), icon="✅")
            st.success(result.get("message", "Student added."))
            st.rerun()

with edit_tab:
    st.subheader("Edit a student")
    if not all_students:
        st.info("There are no students to edit.")
    else:
        student_ids = [student["id"] for student in all_students]
        selected_id = st.selectbox("Student ID", student_ids, key="edit_student_id")
        try:
            student = api_request("GET", f"/student/{selected_id}")
        except APIError as error:
            st.error(str(error))
        else:
            with st.form("edit_student_form"):
                name = st.text_input("Full name", value=student["name"])
                email = st.text_input("Email", value=student.get("email", ""))
                course = st.text_input("Course", value=student["course"])
                age = st.number_input(
                    "Age",
                    min_value=1,
                    max_value=99,
                    value=int(student["age"]),
                    step=1,
                )
                marks = st.number_input(
                    "Marks",
                    min_value=0,
                    max_value=100,
                    value=int(student["marks"]),
                    step=1,
                )
                submitted = st.form_submit_button("Save changes", type="primary")

            if submitted:
                payload = {
                    "name": name.strip(),
                    "email": email.strip(),
                    "course": course.strip(),
                    "age": age,
                    "marks": marks,
                }
                try:
                    result = api_request("PUT", f"/update/{selected_id}", payload=payload)
                except APIError as error:
                    st.error(str(error))
                else:
                    st.success(result.get("Message", "Student updated."))
                    st.rerun()

with delete_tab:
    st.subheader("Delete a student")
    if not all_students:
        st.info("There are no students to delete.")
    else:
        student_ids = [student["id"] for student in all_students]
        selected_id = st.selectbox("Student ID to remove", student_ids, key="delete_student_id")
        st.warning("Deleting a student cannot be undone.")
        confirmed = st.checkbox("I understand; delete this student.")
        if st.button("Delete student", type="primary", disabled=not confirmed):
            try:
                result = api_request("DELETE", f"/delete/{selected_id}")
            except APIError as error:
                st.error(str(error))
            else:
                st.success(result.get("message", "Student deleted."))
                st.rerun()
