from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import os
import re
import asyncio
from playwright.async_api import async_playwright
import httpx

# Configuration
SECRET = os.getenv("SECRET_STRING", "anurag2506")
EMAIL = os.getenv("EMAIL", "24f3002629@ds.study.iitm.ac.in")

app = FastAPI()


class QuizRequest(BaseModel):
    email: str
    secret: str
    url: str


@app.post("/quiz")
async def quiz(request: QuizRequest):
    # 1. Auth checks
    if request.secret != SECRET:
        raise HTTPException(status_code=403, detail="Forbidden: Invalid secret")
    if request.email != EMAIL:
        raise HTTPException(status_code=403, detail="Forbidden: Invalid email")
    if not request.url:
        raise HTTPException(status_code=400, detail="Bad Request: missing url field")

    # 2. Fetch and render quiz page
    try:
        page_text = await fetch_rendered_quiz(request.url)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not load quiz page: {e}")

    # 3. Extract submit URL
    submit_url = extract_submit_url(page_text)
    if not submit_url:
        return {
            "status": "quiz loaded",
            "quiz_url": request.url,
            "submit_url_found": False,
            "page_text": page_text,
        }

    # 4. Automatically submit a demo answer
    answer_payload = {
        "email": EMAIL,
        "secret": SECRET,
        "url": request.url,
        "answer": "demo-test",  # Replace with logic for real quizzes
    }

    submit_response = None
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(submit_url, json=answer_payload)
            resp.raise_for_status()
            try:
                submit_response = resp.json()
            except Exception:
                submit_response = resp.text
    except Exception as e:
        submit_response = f"Error submitting answer: {e}"

    return {
        "status": "answer submitted",
        "quiz_url": request.url,
        "submit_url": submit_url,
        "answer_sent": answer_payload["answer"],
        "submit_result": submit_response,
        "page_text_preview": page_text[:300],
    }


async def fetch_rendered_quiz(url):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url, wait_until="networkidle")
        await page.wait_for_timeout(2000)  # Wait 2s for JS, base64, etc.
        page_text = await page.evaluate("() => document.body.innerText")
        await browser.close()
        return page_text


def extract_submit_url(page_text):
    # Match 'post your answer to' OR 'post this json to'
    pattern = r"(?i)post (?:your answer|this json) to\s*(https?://[^\s]+)"
    cleaned_text = page_text.replace("\n", " ")
    match = re.search(pattern, cleaned_text)
    return match.group(1) if match else None


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
