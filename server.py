import os
import cv2
import numpy as np
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from doc_anh import doc_chu, la_che_do_mau
from loc_ma import tim_ma, rut_trich_keywords_kwe
from kho_du_lieu import tra_cuu
from tim_kiem_google import tao_link_google_search

app = FastAPI(title="Hệ thống Nhận diện Linh kiện AI (RapidOCR + Domain-aware KWE + Regex + RapidFuzz)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def trang_chu():
    return FileResponse("static/index.html")


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Tệp ảnh trống hoặc không hợp lệ.")

    nparr = np.frombuffer(image_bytes, np.uint8)
    decoded_check = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if decoded_check is None:
        raise HTTPException(status_code=400, detail="Vui lòng tải lên tệp hình ảnh hợp lệ.")

    try:
        chu_ocr = await run_in_threadpool(doc_chu, image_bytes)
        che_do_mau = la_che_do_mau(chu_ocr)

        keywords_kwe = rut_trich_keywords_kwe(chu_ocr, top_k=3)
        cau_truy_van, google_search_url = tao_link_google_search(keywords_kwe)

        ma_linh_kien = tim_ma(chu_ocr)
        thong_tin_kho = tra_cuu(ma_linh_kien) if ma_linh_kien else None

        co_ket_qua = bool(keywords_kwe or thong_tin_kho or cau_truy_van)

        return {
            "thanh_cong": co_ket_qua,
            "che_do_mau": che_do_mau,
            "chu_tho_ocr": chu_ocr,
            "keywords_kwe": keywords_kwe,
            "cau_truy_van_google": cau_truy_van,
            "google_search_url": google_search_url,
            "du_lieu_kho": thong_tin_kho,
            "thong_bao": "" if co_ket_qua else "Không rút trích được từ khóa kỹ thuật nào từ ảnh."
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi xử lý hệ thống: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=True)
