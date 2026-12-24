
# ============================================================
# AFRAH STUDIO AI V6.0
# POLLINATIONS AI EDITION
# PYTHON 3.12
# ============================================================

import os
import sys
import io
import re
import json
import time
import math
import uuid
import random
import getpass
import zipfile
import hashlib
import threading
import subprocess
import webbrowser
import importlib.util

from pathlib import Path
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor

# ============================================================
# AUTOMATIC LIBRARY INSTALLATION
# ============================================================

import base64

AFRAH_HOSTED = (
    os.getenv("VERCEL") == "1"
    or __name__ != "__main__"
)

PACKAGES = {
    "flask": "flask",
    "requests": "requests",
    "numpy": "numpy",
    "PIL": "pillow",
    "sklearn": "scikit-learn",
    "joblib": "joblib"
}

if not AFRAH_HOSTED:
    for module, package in PACKAGES.items():
        try:
            available = importlib.util.find_spec(module)
        except ModuleNotFoundError:
            available = None

        if available is None:
            print("Installing:", package)

            subprocess.check_call([
                sys.executable,
                "-m",
                "pip",
                "install",
                package
            ])

import requests
if not AFRAH_HOSTED:
    import numpy as np
    import joblib

from PIL import Image, ImageOps

from flask import (
    Flask,
    request,
    jsonify,
    render_template_string,
    send_from_directory
)

if not AFRAH_HOSTED:
    from sklearn.svm import SVC
    from sklearn.ensemble import ExtraTreesClassifier
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import (
        accuracy_score,
        classification_report,
        confusion_matrix
    )

# ============================================================
# APPLICATION SETTINGS
# ============================================================

ROOT = Path(__file__).resolve().parent

IMAGE_DIR = ROOT / "generated_images"
MODEL_DIR = ROOT / "models"
REPORT_DIR = ROOT / "reports"

if not AFRAH_HOSTED:
    for folder in [
        IMAGE_DIR,
        MODEL_DIR,
        REPORT_DIR
    ]:
        folder.mkdir(
            parents=True,
            exist_ok=True
        )

MODEL_FILE = MODEL_DIR / "afrah_v5_models.joblib"

REPORT_FILE = REPORT_DIR / "afrah_v6_report.json"

HOST = "127.0.0.1"
PORT = 5090

API_KEY = os.getenv("POLLINATIONS_API_KEY", "").strip()

IMAGE_MODEL = "flux"

TEXT_MODEL = "openai"

API_BASE = "https://gen.pollinations.ai"

FREE_IMAGE_API = (
    "https://image.pollinations.ai/prompt/"
)

CONNECT_TIMEOUT = 10
READ_TIMEOUT = 90

MODELS = {}
SCORES = {}

DATASET = []
CAPTIONS = {}

JOBS = {}

JOB_LOCK = threading.Lock()

if not AFRAH_HOSTED:
    EXECUTOR = ThreadPoolExecutor(
        max_workers=1
    )

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = (
    15 * 1024 * 1024
)

ROOM_NAMES = {
    "bed": "Bedroom",
    "bedroom": "Bedroom",
    "bath": "Bathroom",
    "bathroom": "Bathroom",
    "living": "Living room",
    "livingroom": "Living room",
    "kitchen": "Kitchen",
    "dining": "Dining room",
    "diningroom": "Dining room",
    "office": "Office",
    "garden": "Garden",
    "exterior": "Exterior"
}

# ============================================================
# API CONNECTION
# ============================================================

def connect_pollinations():

    global API_KEY

    print("\n" + "=" * 65)
    print("AFRAH STUDIO AI V6.0")
    print("PROVIDER: POLLINATIONS AI")
    print("IMAGE MODEL:", IMAGE_MODEL)
    print("RUNNING FILE:", ROOT / Path(__file__).name)
    print("=" * 65)

    API_KEY = os.getenv(
        "POLLINATIONS_API_KEY",
        ""
    ).strip()

    if not API_KEY:

        API_KEY = getpass.getpass(
            "Enter Pollinations API key (hidden): "
        ).strip()

    if not API_KEY:

        print(
            "No API key entered. "
            "Only optional public image generation "
            "will be attempted."
        )

    else:

        print("Pollinations API key loaded.")
        print("Authentication will be checked on request.")

    print("OpenAI API: Disabled")
    print("Google Gemini API: Disabled")
    print("DeepAI API: Disabled")

    print(
        "Image read timeout:",
        READ_TIMEOUT,
        "seconds"
    )


def headers():

    result = {
        "Accept": "application/json"
    }

    if API_KEY:

        result["Authorization"] = (
            f"Bearer {API_KEY}"
        )

    return result

# ============================================================
# ERROR HANDLING
# ============================================================

class ProviderError(Exception):

    def __init__(self, status, message):

        self.status = status

        super().__init__(message)


def redact(message):

    message = str(message)

    if API_KEY:

        message = message.replace(
            API_KEY,
            "[REDACTED]"
        )

    return message


def format_error(error):

    status = getattr(
        error,
        "status",
        None
    )

    if isinstance(
        error,
        requests.exceptions.Timeout
    ):

        return (
            "Image request timed out. "
            "The provider is taking too long. "
            "Please check the gallery before retrying."
        )

    if status == 401:

        explanation = (
            "Pollinations rejected the API key."
        )

    elif status == 402:

        explanation = (
            "Your Pollinations account has "
            "insufficient Pollen balance."
        )

    elif status == 403:

        explanation = (
            "The API key does not have permission "
            "for this request."
        )

    elif status == 429:

        explanation = (
            "Pollinations rate limit exceeded. "
            "Wait before making another request."
        )

    elif status == 404:

        explanation = (
            "The requested API endpoint or model "
            "is unavailable."
        )

    elif status in (500, 502, 503, 504):

        explanation = (
            "Pollinations is temporarily unavailable."
        )

    else:

        explanation = "Request failed."

    return (
        explanation
        + "\nProvider: Pollinations AI"
        + "\nStatus: "
        + str(status or "Unavailable")
        + "\nDetails: "
        + redact(error)
    )


def error_response(error):

    if (
        isinstance(error, ProviderError)
        and request.endpoint == "api_generate"
    ):

        delay = getattr(
            error,
            "retry_free",
            0
        )

        return jsonify(

            success=False,

            error=str(error),

            retry_free=delay

        ), error.status

    message = format_error(error)

    print(message, flush=True)

    return jsonify({
        "success": False,
        "error": message
    }), 400

# ============================================================
# DATASET MANAGEMENT
# ============================================================

def detect_label(filename):

    parts = re.split(
        r"[/\\]",
        str(filename)
    )

    for part in reversed(parts):

        normalized = re.sub(
            r"[^a-z]",
            "",
            Path(part).stem.lower()
        )

        for key in sorted(
            ROOM_NAMES,
            key=len,
            reverse=True
        ):

            if normalized.startswith(key):

                return ROOM_NAMES[key]

    return None


def load_dataset():

    DATASET.clear()
    CAPTIONS.clear()

    extensions = {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp"
    }

    folders = [
        ROOT / "dataset",
        ROOT / "data",
        ROOT / "House_Room_Dataset",
        ROOT / "images",
        ROOT / "photos"
    ]

    seen_paths = set()

    for folder in folders:

        if not folder.exists():

            continue

        for path in folder.rglob("*"):

            if not path.is_file():

                continue

            resolved = str(path.resolve())

            if resolved in seen_paths:

                continue

            seen_paths.add(resolved)

            if path.suffix.lower() in extensions:

                DATASET.append({
                    "type": "file",
                    "path": resolved,
                    "label": detect_label(
                        path.relative_to(folder)
                    )
                })

            elif path.suffix.lower() == ".txt":

                try:

                    CAPTIONS[resolved] = (
                        path.read_text(
                            encoding="utf-8",
                            errors="replace"
                        )[:5000]
                    )

                except OSError:

                    pass

    archive_path = ROOT / "archive.zip"

    if archive_path.exists():

        try:

            with zipfile.ZipFile(
                archive_path
            ) as archive:

                for member in archive.infolist():

                    if member.is_dir():

                        continue

                    if member.file_size > 20000000:

                        continue

                    extension = Path(
                        member.filename
                    ).suffix.lower()

                    if extension in extensions:

                        DATASET.append({
                            "type": "zip",
                            "path": member.filename,
                            "label": detect_label(
                                member.filename
                            )
                        })

                    elif extension == ".txt":

                        CAPTIONS[
                            member.filename
                        ] = archive.read(
                            member.filename
                        ).decode(
                            "utf-8",
                            errors="replace"
                        )[:5000]

        except zipfile.BadZipFile:

            print("Invalid archive.zip file.")

    print(
        len(DATASET),
        "photos and",
        len(CAPTIONS),
        "captions found."
    )


def read_dataset_image(item):

    if item["type"] == "file":

        return Path(
            item["path"]
        ).read_bytes()

    with zipfile.ZipFile(
        ROOT / "archive.zip"
    ) as archive:

        return archive.read(
            item["path"]
        )

# ============================================================
# IMAGE PROCESSING
# ============================================================

def open_image(data):

    with Image.open(
        io.BytesIO(data)
    ) as image:

        if image.width * image.height > 24000000:

            raise ValueError(
                "Image resolution is too large."
            )

        return ImageOps.exif_transpose(
            image
        ).convert("RGB")


def extract_features(image):

    image = image.resize(
        (128, 128)
    )

    rgb = np.asarray(
        image,
        dtype=np.float32
    ) / 255.0

    gray = rgb.mean(axis=2)

    gy, gx = np.gradient(gray)

    magnitude = np.hypot(
        gx,
        gy
    )

    angle = (
        np.arctan2(gy, gx) + np.pi
    ) % (2 * np.pi)

    features = []

    for channel in range(3):

        histogram, _ = np.histogram(
            rgb[:, :, channel],
            bins=32,
            range=(0, 1)
        )

        features.extend(
            histogram / max(
                histogram.sum(),
                1
            )
        )

    for y in range(0, 128, 16):

        for x in range(0, 128, 16):

            histogram, _ = np.histogram(

                angle[
                    y:y + 16,
                    x:x + 16
                ],

                bins=9,

                range=(0, 2 * np.pi),

                weights=magnitude[
                    y:y + 16,
                    x:x + 16
                ]
            )

            features.extend(
                histogram / (
                    np.linalg.norm(histogram)
                    + 1e-6
                )
            )

    blocks = rgb.reshape(
        4, 32, 4, 32, 3
    )

    features.extend(
        blocks.mean((1, 3)).ravel()
    )

    features.extend(
        blocks.std((1, 3)).ravel()
    )

    return np.asarray(
        features,
        dtype=np.float32
    )

# ============================================================
# TRAINING AND TESTING
# ============================================================

def train_models():

    global MODELS, SCORES

    print("\nPreparing training dataset...")

    X = []
    Y = []
    augmented = []

    seen = set()

    for index, item in enumerate(DATASET):

        if not item["label"]:

            continue

        try:

            image = open_image(
                read_dataset_image(item)
            )

            small = image.resize(
                (64, 64)
            )

            identifier = hashlib.sha256(

                min(
                    small.tobytes(),
                    ImageOps.mirror(
                        small
                    ).tobytes()
                )

            ).hexdigest()

            if identifier in seen:

                continue

            seen.add(identifier)

            X.append(
                extract_features(image)
            )

            augmented.append(
                extract_features(
                    ImageOps.mirror(image)
                )
            )

            Y.append(
                item["label"]
            )

            if (index + 1) % 50 == 0:

                print(
                    "Processed:",
                    index + 1
                )

        except Exception as error:

            print(
                "Skipped image:",
                item["path"],
                redact(error)
            )

    counts = {
        label: Y.count(label)
        for label in set(Y)
    }

    indices = [

        i for i, label in enumerate(Y)

        if counts[label] >= 5
    ]

    X = np.asarray([
        X[i] for i in indices
    ])

    augmented = np.asarray([
        augmented[i] for i in indices
    ])

    Y = np.asarray([
        Y[i] for i in indices
    ])

    classes = sorted(set(Y))

    if len(classes) < 2:

        print(
            "Training requires at least two "
            "room categories with five images each."
        )

        return

    test_count = max(
        len(classes),
        math.ceil(len(Y) * 0.20)
    )

    train_ids, test_ids = train_test_split(

        np.arange(len(Y)),

        test_size=test_count,

        random_state=42,

        stratify=Y
    )

    X_train = np.vstack([
        X[train_ids],
        augmented[train_ids]
    ])

    Y_train = np.tile(
        Y[train_ids],
        2
    )

    X_test = X[test_ids]

    Y_test = Y[test_ids]

    MODELS = {

        "SVM": make_pipeline(

            StandardScaler(),

            SVC(
                C=10,
                gamma="scale",
                probability=True,
                random_state=42
            )
        ),

        "Extra Trees": ExtraTreesClassifier(

            n_estimators=300,

            n_jobs=-1,

            random_state=42,

            class_weight="balanced"
        )
    }

    SCORES = {}

    report = {

        "dataset_images": len(Y),

        "training_images": len(train_ids),

        "testing_images": len(test_ids),

        "models": {}
    }

    for name, model in MODELS.items():

        print("\nTraining:", name)

        model.fit(
            X_train,
            Y_train
        )

        predictions = model.predict(
            X_test
        )

        metrics = classification_report(

            Y_test,

            predictions,

            output_dict=True,

            zero_division=0
        )

        SCORES[name] = {

            "accuracy": round(
                accuracy_score(
                    Y_test,
                    predictions
                ) * 100,
                2
            ),

            "precision": round(
                metrics["macro avg"]["precision"]
                * 100,
                2
            ),

            "recall": round(
                metrics["macro avg"]["recall"]
                * 100,
                2
            ),

            "f1": round(
                metrics["macro avg"]["f1-score"]
                * 100,
                2
            )
        }

        report["models"][name] = {

            "metrics": SCORES[name],

            "classification_report": metrics,

            "confusion_matrix": confusion_matrix(

                Y_test,

                predictions,

                labels=classes

            ).tolist(),

            "classes": classes
        }

        print(
            name,
            "Accuracy:",
            SCORES[name]["accuracy"],
            "%"
        )

    joblib.dump({

        "models": MODELS,

        "scores": SCORES

    }, MODEL_FILE)

    REPORT_FILE.write_text(

        json.dumps(
            report,
            indent=4
        ),

        encoding="utf-8"
    )

    print("\n" + "=" * 65)
    print("TRAINING AND TESTING COMPLETED")
    print("=" * 65)


def load_models():

    global MODELS, SCORES

    if MODEL_FILE.exists():

        try:

            saved = joblib.load(
                MODEL_FILE
            )

            MODELS = saved["models"]

            SCORES = saved["scores"]

            print(
                "Existing trained models loaded."
            )

        except Exception as error:

            print(
                "Model loading failed:",
                redact(error)
            )

    else:

        print(
            "No compatible trained models found. "
            "Run --train when ready."
        )

# ============================================================
# INPUT VALIDATION
# ============================================================

def validate_prompt(value):

    value = str(
        value or ""
    ).strip()

    if not value:

        raise ValueError(
            "Please describe your image."
        )

    if len(value) > 2500:

        raise ValueError(
            "Please use a description "
            "under 2500 characters."
        )

    if API_KEY and API_KEY in value:

        raise ValueError(
            "Do not include API keys in prompts."
        )

    return value


def positive_number(value):

    number = float(
        value or 0
    )

    if (
        not math.isfinite(number)
        or number < 0
    ):

        raise ValueError(
            "Enter a valid positive number."
        )

    return number

# ============================================================
# SMART IMAGE PROMPT ENGINE
# ============================================================

def build_prompt(data):

    description = validate_prompt(
        data.get("prompt")
    )

    prompt = description

    optional = {

        "Room": data.get("room"),

        "Style": data.get("style"),

        "Colour": data.get("colour"),

        "Lighting": data.get("lighting"),

        "Camera": data.get("camera")
    }

    for label, value in optional.items():

        if value:

            prompt += (
                f". {label}: {str(value)[:100]}"
            )

    if data.get(
        "photorealistic",
        True
    ):

        prompt += (
            ". Photorealistic, professional photography, "
            "realistic materials, accurate proportions, "
            "natural shadows, high visual detail."
        )

    return prompt


def image_dimensions(ratio, free=False):

    dimensions = {

        "1:1": (1024, 1024),

        "16:9": (1024, 576),

        "9:16": (576, 1024),

        "4:3": (1024, 768),

        "3:4": (768, 1024)
    }

    width, height = dimensions.get(
        ratio,
        (1024, 576)
    )

    if free:

        scale = min(
            768 / width,
            768 / height,
            1
        )

        width = max(
            64,
            int(width * scale / 64) * 64
        )

        height = max(
            64,
            int(height * scale / 64) * 64
        )

    return width, height

# ============================================================
# POLLINATIONS IMAGE GENERATION
# ============================================================

def download_image(
    url,
    params,
    authenticated=True
):

    request_headers = {

        "Accept": "image/*"
    }

    if authenticated and API_KEY:

        request_headers[
            "Authorization"
        ] = f"Bearer {API_KEY}"

    with requests.get(

        url,

        headers=request_headers,

        params=params,

        timeout=(
            CONNECT_TIMEOUT,
            READ_TIMEOUT
        ),

        stream=True

    ) as response:

        code = response.status_code

        mime = response.headers.get(
            "Content-Type",
            ""
        ).split(";")[0].strip().lower()

        if code != 200:

            delay = response.headers.get(
                "Retry-After",
                ""
            ).strip() or "45"

            wait = (
                max(45, int(delay))
                if delay.isdigit() and len(delay) < 8
                else None
            )

            retry = 0

            if not authenticated and code in (402, 429):

                code = 429

                msg = "Free image limit reached."

            elif code == 503:

                msg = (
                    "Pollinations is temporarily "
                    "unavailable (HTTP 503)."
                )

                if (
                    not authenticated
                    and not API_KEY
                    and wait
                    and wait <= 60
                ):

                    retry = wait

            else:

                msg = {

                    401: "Pollinations rejected the API key.",

                    402: "Insufficient Pollen balance.",

                    403: "Pollinations denied this request.",

                    429: "Pollinations rate limit reached."

                }.get(

                    code,

                    f"Pollinations returned HTTP {code}."
                )

            if code in (429, 503):

                msg += (
                    f" Try again in {wait} seconds."
                    if wait
                    else " Try again later."
                )

            err = ProviderError(

                code if 400 <= code <= 599 else 502,

                msg
            )

            err.retry_free = retry

            raise err

        if mime not in (

            "image/jpeg",

            "image/png",

            "image/webp"

        ):

            raise ProviderError(

                502,

                "Pollinations did not return a supported image."
            )

        buffer = io.BytesIO()

        for chunk in response.iter_content(
            chunk_size=65536
        ):

            if chunk:

                buffer.write(chunk)

            if buffer.tell() > 25000000:

                raise RuntimeError(
                    "Generated image exceeds size limit."
                )

        return buffer.getvalue()


def generate_image(data, progress=None):

    start = time.monotonic()

    prompt = build_prompt(data)

    ratio = data.get(
        "ratio",
        "16:9"
    )

    seed = random.randint(
        1,
        2147483647
    )

    model = str(
        data.get("model", IMAGE_MODEL)
    )

    if model not in {
        "flux",
        "turbo"
    }:

        model = IMAGE_MODEL

    width, height = image_dimensions(
        ratio
    )

    encoded_prompt = quote(
        prompt,
        safe=""
    )

    allow_fallback = bool(
        data.get("fallback", True)
    )

    provider = "Pollinations Authenticated API"

    print("\n" + "=" * 65)
    print("GENERATING IMAGE")
    print("Provider:", provider)
    print("Model:", model)
    print("Resolution:", width, "x", height)
    print("Seed:", seed)
    print("=" * 65, flush=True)

    image_data = None

    if API_KEY and not data.get("_free_retry"):

        if progress:

            progress(
                "Generating with Pollinations "
                + model.upper()
                + "..."
            )

        try:

            image_data = download_image(

                API_BASE
                + "/image/"
                + encoded_prompt,

                {

                    "model": "zimage" if AFRAH_HOSTED and model == "turbo" else model,

                    "width": width,

                    "height": height,

                    "seed": seed
                },

                authenticated=True
            )

        except ProviderError as error:

            if (
                error.status == 402
                and allow_fallback
            ):

                print(
                    "Insufficient Pollen balance. "
                    "Attempting public fallback.",
                    flush=True
                )

            else:

                raise

    if image_data is None:

        if not allow_fallback:

            raise RuntimeError(
                "No available authenticated image "
                "generation and fallback is disabled."
            )

        provider = "Pollinations Public Fallback"

        width, height = image_dimensions(
            ratio,
            free=True
        )

        if progress:

            progress(
                "Trying optional public image service..."
            )

        print(
            "Attempting public image endpoint.",
            flush=True
        )

        image_data = download_image(

            FREE_IMAGE_API + encoded_prompt,

            {

                "width": width,

                "height": height,

                "seed": seed
            },

            authenticated=False
        )

        model = "Public service default"

    try:

        image = open_image(image_data)

    except (

        OSError,

        ValueError,

        Image.DecompressionBombError

    ):

        raise ProviderError(

            502,

            "Pollinations returned a damaged image."

        ) from None

    filename = (
        "afrah_pollinations_"
        + uuid.uuid4().hex
        + ".png"
    )

    destination = io.BytesIO() if AFRAH_HOSTED else IMAGE_DIR / filename

    image.save(

        destination,

        format="PNG",

        compress_level=1
    )

    elapsed = round(
        time.monotonic() - start,
        2
    )

    print(
        "IMAGE GENERATED SUCCESSFULLY",
        flush=True
    )

    print(
        "Generation time:",
        elapsed,
        "seconds",
        flush=True
    )

    print(
        "Saved:",
        destination,
        flush=True
    )

    return {

        "success": True,

        "url": destination if AFRAH_HOSTED else "/generated/" + filename,

        "filename": filename,

        "provider": provider,

        "model": model,

        "width": image.width,

        "height": image.height,

        "elapsed": elapsed,

        "seed": seed,

        "prompt": prompt
    }

# ============================================================
# BACKGROUND IMAGE JOBS
# ============================================================

def image_worker(job_id, data):

    def update_progress(message):

        with JOB_LOCK:

            JOBS[job_id]["message"] = message

    with JOB_LOCK:

        JOBS[job_id]["status"] = "generating"

    try:

        result = generate_image(
            data,
            progress=update_progress
        )

        with JOB_LOCK:

            JOBS[job_id].update({

                "status": "completed",

                "result": result,

                "finished": time.monotonic()
            })

    except Exception as error:

        message = format_error(error)

        print(message, flush=True)

        with JOB_LOCK:

            JOBS[job_id].update({

                "status": "failed",

                "error": message,

                "finished": time.monotonic()
            })


def start_image_job(data):

    validate_prompt(
        data.get("prompt")
    )

    with JOB_LOCK:

        now = time.monotonic()

        expired = [

            job_id

            for job_id, job in JOBS.items()

            if job.get("finished")

            and now - job["finished"] > 3600
        ]

        for job_id in expired:

            del JOBS[job_id]

        for job in JOBS.values():

            if job["status"] in {
                "queued",
                "generating"
            }:

                raise RuntimeError(

                    "An image request is already running. "
                    "Please wait for it to finish."
                )

        job_id = uuid.uuid4().hex

        JOBS[job_id] = {

            "status": "queued",

            "started": now,

            "message": "Connecting to Pollinations..."
        }

    EXECUTOR.submit(

        image_worker,

        job_id,

        data
    )

    return job_id

# ============================================================
# POLLINATIONS AI CHAT
# ============================================================

def chat_with_ai(data):

    if not API_KEY:

        raise RuntimeError(
            "An API key is required for AI chat."
        )

    message = validate_prompt(
        data.get("message")
    )

    messages = [{

        "role": "system",

        "content": (
            "You are Afrah Studio AI, a professional "
            "architecture and interior design assistant. "
            "Help users with room design, architecture, "
            "furniture, materials, landscaping, lighting "
            "and budget estimates. "
            "Use AED for UAE budget estimates. "
            "Clearly distinguish estimates from facts. "
            "Never claim to generate images unless "
            "the image-generation system succeeds."
        )
    }]

    history = data.get(
        "history",
        []
    )

    for item in history[-10:]:

        role = item.get("role")

        if role in {
            "user",
            "assistant"
        }:

            messages.append({

                "role": role,

                "content": str(
                    item.get("content", "")
                )[:4000]
            })

    messages.append({

        "role": "user",

        "content": message
    })

    response = requests.post(

        API_BASE + "/v1/chat/completions",

        headers=headers(),

        json={

            "model": TEXT_MODEL,

            "messages": messages,

            "stream": False
        },

        timeout=(
            CONNECT_TIMEOUT,
            READ_TIMEOUT
        )
    )

    if response.status_code != 200:

        raise ProviderError(

            response.status_code,

            redact(response.text[:1500])
        )

    result = response.json()

    choices = result.get(
        "choices",
        []
    )

    if not choices:

        raise RuntimeError(
            "AI assistant returned no answer."
        )

    return choices[0]["message"]["content"]

# ============================================================
# ROOM RECOGNITION
# ============================================================

def classify_room(data):

    if not MODELS:

        raise RuntimeError(
            "Train the classification models first."
        )

    image = open_image(data)

    features = extract_features(
        image
    ).reshape(1, -1)

    predictions = {}

    for name, model in MODELS.items():

        label = model.predict(
            features
        )[0]

        probabilities = model.predict_proba(
            features
        )[0]

        index = list(
            model.classes_
        ).index(label)

        predictions[name] = {

            "room": str(label),

            "confidence": round(

                float(probabilities[index])
                * 100,

                2
            )
        }

    return predictions

# ============================================================
# BUDGET CALCULATOR
# ============================================================

def calculate_budget(data):

    length = positive_number(
        data.get("length")
    )

    width = positive_number(
        data.get("width")
    )

    rate = positive_number(
        data.get("rate")
    )

    budget = positive_number(
        data.get("budget")
    )

    reserve = positive_number(
        data.get("reserve")
    )

    if reserve > 100:

        raise ValueError(
            "Contingency cannot exceed 100%."
        )

    area = length * width

    base = area * rate

    contingency = base * reserve / 100

    total = base + contingency

    return {

        "area": round(area, 2),

        "base_cost": round(base, 2),

        "contingency": round(contingency, 2),

        "total": round(total, 2),

        "remaining": round(
            budget - total,
            2
        )
    }

# ============================================================
# FURNITURE LAYOUT GENERATOR
# ============================================================

FURNITURE = {

    "Bedroom": [
        ("King bed", 1.8, 2.0),
        ("Wardrobe", 2.0, 0.6),
        ("Bench", 1.1, 0.4)
    ],

    "Living room": [
        ("Sofa", 2.2, 0.9),
        ("Coffee table", 1.1, 0.6),
        ("TV console", 1.8, 0.4)
    ],

    "Kitchen": [
        ("Counter", 2.5, 0.6),
        ("Island", 1.5, 0.8),
        ("Storage", 2.0, 0.6)
    ],

    "Bathroom": [
        ("Vanity", 1.1, 0.5),
        ("Shower", 0.9, 0.9)
    ],

    "Dining room": [
        ("Dining table", 1.8, 0.9),
        ("Sideboard", 1.6, 0.4)
    ],

    "Office": [
        ("Desk", 1.5, 0.7),
        ("Chair", 0.6, 0.6),
        ("Storage", 1.5, 0.5)
    ]
}


def create_layout(data):

    length = positive_number(
        data.get("length")
    )

    width = positive_number(
        data.get("width")
    )

    furniture = FURNITURE.get(
        data.get("room"),
        []
    )

    if (
        not furniture
        or length <= 0
        or width <= 0
    ):

        raise ValueError(
            "Enter valid room dimensions."
        )

    depth = sum(
        item[2]
        for item in furniture
    )

    gap = (
        width - depth
    ) / (
        len(furniture) + 1
    )

    if gap < 0.3:

        raise ValueError(
            "Room is too small for this arrangement."
        )

    items = []

    y = gap

    for name, w, h in furniture:

        if w > length:

            raise ValueError(
                "Furniture exceeds room dimensions."
            )

        items.append({

            "name": name,

            "x": (length - w) / 2,

            "y": y,

            "width": w,

            "height": h
        })

        y += h + gap

    return {

        "length": length,

        "width": width,

        "items": items
    }

# ============================================================
# LOCAL SERVER SECURITY
# ============================================================

@app.before_request
def protect_server():

    if AFRAH_HOSTED:

        if request.method == "POST":

            if request.headers.get("Origin") != (
                "https://" + request.host
            ):

                return jsonify(
                    error="Invalid request origin."
                ), 403

        return

    allowed_hosts = {

        f"127.0.0.1:{PORT}",

        f"localhost:{PORT}"
    }

    if request.host not in allowed_hosts:

        return jsonify({

            "error": "Invalid host."

        }), 403

    if request.method == "POST":

        allowed_origins = {

            f"http://127.0.0.1:{PORT}",

            f"http://localhost:{PORT}"
        }

        if request.headers.get(
            "Origin"
        ) not in allowed_origins:

            return jsonify({

                "error": "Invalid request origin."

            }), 403

# ============================================================
# FLASK WEBSITE ROUTES
# ============================================================

@app.route("/")
def home():

    return render_template_string(
        HTML, hosted=AFRAH_HOSTED
    )


@app.route("/api/config")
def api_config():

    return jsonify({

        "provider": "Pollinations AI",

        "key_loaded": bool(API_KEY),

        "image_model": IMAGE_MODEL,

        "text_model": TEXT_MODEL,

        "dataset": len(DATASET),

        "captions": len(CAPTIONS),

        "scores": SCORES,

        "timeout": READ_TIMEOUT
    })


@app.route(
    "/api/generate",
    methods=["POST"]
)
def api_generate():

    try:

        data = request.get_json()

        if AFRAH_HOSTED:

            result = generate_image(data)

            png = result.pop("url").getvalue()

            if len(png) > 3000000:

                return jsonify(

                    error="Image too large for Vercel."

                ), 413

            result["png"] = base64.b64encode(
                png
            ).decode("ascii")

            return jsonify(result)

        job_id = start_image_job(
            data
        )

        return jsonify({

            "success": True,

            "job_id": job_id

        }), 202

    except Exception as error:

        return error_response(error)


@app.route("/api/job/<job_id>")
def api_job(job_id):

    with JOB_LOCK:

        job = JOBS.get(job_id)

        if job is None:

            return jsonify({

                "error": "Job not found."

            }), 404

        result = {

            "status": job["status"],

            "elapsed": round(

                time.monotonic()
                - job["started"],

                1
            ),

            "message": job.get(
                "message",
                ""
            )
        }

        if job["status"] == "completed":

            result["result"] = job["result"]

        elif job["status"] == "failed":

            result["error"] = job["error"]

        return jsonify(result)


@app.route(
    "/api/chat",
    methods=["POST"]
)
def api_chat():

    try:

        return jsonify({

            "success": True,

            "answer": chat_with_ai(
                request.get_json()
            )
        })

    except Exception as error:

        return error_response(error)


@app.route(
    "/api/predict",
    methods=["POST"]
)
def api_predict():

    try:

        file = request.files.get(
            "image"
        )

        if file is None:

            raise ValueError(
                "Select an image first."
            )

        return jsonify(
            classify_room(
                file.read()
            )
        )

    except Exception as error:

        return error_response(error)


@app.route(
    "/api/budget",
    methods=["POST"]
)
def api_budget():

    try:

        return jsonify(

            calculate_budget(
                request.get_json()
            )
        )

    except Exception as error:

        return error_response(error)


@app.route(
    "/api/layout",
    methods=["POST"]
)
def api_layout():

    try:

        return jsonify(

            create_layout(
                request.get_json()
            )
        )

    except Exception as error:

        return error_response(error)


@app.route("/api/gallery")
def api_gallery():

    if AFRAH_HOSTED:

        return jsonify([])

    files = sorted(

        IMAGE_DIR.glob("*.png"),

        key=lambda path: path.stat().st_mtime,

        reverse=True
    )

    return jsonify([

        {

            "filename": path.name,

            "url": "/generated/" + path.name
        }

        for path in files[:100]
    ])


@app.route("/generated/<path:filename>")
def generated_image(filename):

    if AFRAH_HOSTED:

        return jsonify(
            error="Image unavailable."
        ), 404

    return send_from_directory(

        IMAGE_DIR,

        filename
    )

# ============================================================
# COMPLETE WEBSITE
# ============================================================

HTML = r"""
<!DOCTYPE html>
<html lang="en">

<head>

<meta charset="UTF-8">

<meta name="viewport"
content="width=device-width, initial-scale=1">

<title>Afrah Studio AI V6.0</title>

<style>

* {
    box-sizing: border-box;
}

:root {

    --background: #0d1410;
    --sidebar: #151e18;
    --panel: #202b23;
    --border: #384c3d;
    --gold: #d7b77d;
    --text: #f3f6f1;
    --muted: #a8b9ab;
    --green: #a7d8ae;
}

body {

    margin: 0;
    font-family: Arial, sans-serif;
    background: var(--background);
    color: var(--text);
}

aside {

    position: fixed;
    width: 245px;
    height: 100vh;
    background: var(--sidebar);
    border-right: 1px solid var(--border);
    padding: 25px 18px;
    overflow-y: auto;
}

.brand {

    font-family: Georgia, serif;
    font-size: 30px;
    color: var(--gold);
    margin-bottom: 12px;
}

.subtitle {

    color: var(--muted);
    font-size: 13px;
    line-height: 1.8;
    margin-bottom: 25px;
}

.nav {

    width: 100%;
    text-align: left;
    margin-bottom: 10px;
    background: transparent;
}

main {

    margin-left: 245px;
    padding: 28px;
}

.topbar {

    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 15px;
    margin-bottom: 25px;
}

h1, h2 {

    font-family: Georgia, serif;
    font-weight: normal;
}

h1 {

    font-size: 32px;
    margin: 0;
}

h2 {

    margin-top: 0;
}

.panel {

    display: none;
}

.panel.active {

    display: block;
}

.workspace {

    display: grid;
    grid-template-columns:
        minmax(270px, 350px)
        minmax(0, 1fr);

    gap: 20px;
}

.card {

    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 23px;
    margin-bottom: 20px;
}

label {

    display: block;
    margin: 15px 0 8px;
    color: var(--muted);
    font-size: 13px;
}

input, select, textarea {

    width: 100%;
    background: #101813;
    border: 1px solid var(--border);
    color: var(--text);
    padding: 12px;
    border-radius: 8px;
    font: inherit;
}

input[type="checkbox"] {

    width: auto;
    margin-right: 8px;
}

textarea {

    resize: vertical;
    line-height: 1.7;
}

button {

    background: #344b39;
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 12px 16px;
    cursor: pointer;
    font: inherit;
}

button:hover {

    background: #48654e;
}

button:disabled {

    opacity: 0.5;
    cursor: wait;
}

.primary {

    background: var(--gold);
    color: #151a14;
    font-weight: bold;
}

.primary:hover {

    background: #e7c98f;
}

.full {

    width: 100%;
    margin-top: 20px;
}

.actions {

    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 18px;
}

.row {

    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 15px;
}

.muted {

    color: var(--muted);
    font-size: 13px;
    line-height: 1.7;
}

.result {

    white-space: pre-wrap;
    overflow-wrap: anywhere;
    line-height: 1.7;
    margin-top: 15px;
}

.success {

    color: #a5d4ae;
}

.error {

    color: #ffaaaa;
}

#connection {

    color: var(--green);
    font-size: 13px;
}

#imageContainer {

    min-height: 430px;
    background: #101813;
    border: 1px dashed var(--border);
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
}

#imageContainer img {

    width: 100%;
    height: auto;
    display: block;
}

.placeholder {

    padding: 25px;
    text-align: center;
    color: var(--muted);
    line-height: 1.8;
}

.loading {

    text-align: center;
    padding: 35px;
}

.spinner {

    width: 48px;
    height: 48px;
    border: 4px solid var(--border);
    border-top-color: var(--gold);
    border-radius: 50%;
    animation: spin 0.9s linear infinite;
    margin: 20px auto;
}

@keyframes spin {

    to {
        transform: rotate(360deg);
    }
}

.timer {

    font-size: 34px;
    color: var(--gold);
    margin: 18px 0;
    font-variant-numeric: tabular-nums;
}

#chatMessages {

    min-height: 300px;
    max-height: 650px;
    overflow-y: auto;
    margin-bottom: 20px;
}

.message {

    padding: 17px;
    margin-bottom: 15px;
    border-radius: 12px;
    line-height: 1.7;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}

.user {

    background: #36563e;
    margin-left: 15%;
}

.assistant {

    background: #121c15;
    margin-right: 15%;
}

.message img {

    width: 100%;
    border-radius: 10px;
    margin-top: 15px;
}

#galleryGrid {

    display: grid;
    grid-template-columns:
        repeat(auto-fill, minmax(230px, 1fr));

    gap: 18px;
}

#galleryGrid img {

    width: 100%;
    border-radius: 12px;
}

#layoutResult svg {

    width: 100%;
    max-height: 500px;
    margin-top: 20px;
}

a {

    color: var(--gold);
}

@media(max-width: 1000px) {

    aside {

        position: static;
        width: 100%;
        height: auto;
    }

    main {

        margin-left: 0;
        padding: 18px;
    }

    .nav {

        width: auto;
    }

    .workspace {

        grid-template-columns: 1fr;
    }

    #imageContainer {

        min-height: 250px;
    }
}

</style>

</head>

<body>

<aside>

<div class="brand">
Afrah Studio AI
</div>

<div class="subtitle">

Architecture & Interior Design

<br>

Pollinations AI Edition

<br>

Version 6.0

</div>

<button class="nav"
onclick="showPanel('studio')">
AI Image Studio
</button>

<button class="nav"
onclick="showPanel('assistant')">
AI Design Assistant
</button>

<button class="nav"
onclick="showPanel('training')">
Training & Testing
</button>

<button class="nav"
onclick="showPanel('recognition')">
Room Recognition
</button>

<button class="nav"
onclick="showPanel('budget')">
Budget Calculator
</button>

<button class="nav"
onclick="showPanel('layout')">
Furniture Layout
</button>

<button class="nav"
onclick="showPanel('gallery');loadGallery()">
Image Gallery
</button>

<button class="nav"
onclick="showPanel('settings')">
API Diagnostics
</button>

</aside>

<main>

<div class="topbar">

<h1>Afrah Design Workspace</h1>

<div id="connection">
Connecting...
</div>

</div>

<!-- IMAGE STUDIO -->

<section id="studio" class="panel active">

<div class="workspace">

<div class="card">

<h2>Generate Your Image</h2>

<label>Describe your requirements</label>

<textarea id="imagePrompt" rows="8"
maxlength="2500"
placeholder="Create a luxury bedroom with black marble walls, golden lighting, king-size bed and elegant furniture."></textarea>

<label>Image generation model</label>

<select id="imageModel">

<option value="flux">
FLUX - Quality
</option>

<option value="turbo">
Turbo - Speed
</option>

</select>

<label>Room type</label>

<select id="room">

<option value="">Automatic</option>

<option>Bedroom</option>

<option>Living room</option>

<option>Kitchen</option>

<option>Bathroom</option>

<option>Dining room</option>

<option>Office</option>

<option>Garden</option>

<option>Exterior</option>

</select>

<label>Design style</label>

<select id="style">

<option value="">From description</option>

<option>Luxury</option>

<option>Modern</option>

<option>Minimalist</option>

<option>Classic</option>

<option>Contemporary</option>

<option>Industrial</option>

<option>Scandinavian</option>

<option>Japandi</option>

<option>Arabic</option>

<option>Bohemian</option>

</select>

<label>Preferred colour</label>

<input id="colour"
placeholder="Black and gold">

<label>Lighting</label>

<select id="lighting">

<option value="">Automatic</option>

<option>Natural daylight</option>

<option>Warm golden lighting</option>

<option>Cool white lighting</option>

<option>Ambient lighting</option>

<option>Evening lighting</option>

</select>

<label>Camera angle</label>

<select id="camera">

<option value="">Automatic</option>

<option>Wide-angle room view</option>

<option>Front view</option>

<option>Corner perspective</option>

<option>Top-down view</option>

<option>Close-up details</option>

</select>

<label>Aspect ratio</label>

<select id="ratio">

<option value="16:9">Landscape 16:9</option>

<option value="1:1">Square 1:1</option>

<option value="9:16">Portrait 9:16</option>

<option value="4:3">Landscape 4:3</option>

<option value="3:4">Portrait 3:4</option>

</select>

<label>

<input type="checkbox"
id="photorealistic" checked>

Photorealistic image

</label>

<label>

<input type="checkbox"
id="fallback" checked>

Allow optional public API fallback

</label>

<button id="generateButton"
class="primary full"
onclick="generateImage()">

Generate AI Image

</button>

<p class="muted">

Images are generated by Pollinations AI.

Authenticated requests may consume Pollen.

Public fallback depends on service availability.

</p>

<div id="status" class="result"></div>

</div>

<div class="card">

<h2>Your Generated Image</h2>

<div id="imageContainer">

<div class="placeholder">

Describe your requirements.

Your original AI-generated image
will appear here.

</div>

</div>

<div class="actions">

<button id="openImageButton"
onclick="openFullImage()" disabled>

Open Full Image

</button>

<button id="copyImageButton"
onclick="copyImage()" disabled>

Copy Image

</button>

<button onclick="generateImage()">

Regenerate

</button>

</div>

<details>

<summary>View generated prompt</summary>

<div id="promptResult"
class="result"></div>

</details>

</div>

</div>

</section>

<!-- AI CHAT -->

<section id="assistant" class="panel">

<div class="card">

<h2>Afrah AI Assistant</h2>

<div id="chatMessages">

<div class="message assistant">

Hello! I am Afrah Studio AI.

Ask me about architecture, interior design,
furniture, landscaping or materials.

You can also ask me to generate an image.

</div>

</div>

<textarea id="chatInput"
rows="4"
placeholder="Ask me anything or describe an image..."></textarea>

<div class="actions">

<button id="chatButton"
class="primary"
onclick="sendChat()">

Send Message

</button>

<button onclick="sendChat(true)">

Generate Image

</button>

<button onclick="clearChat()">

Clear Chat

</button>

</div>

</div>

</section>

<!-- TRAINING -->

<section id="training" class="panel">

<div class="card">

<h2>Training & Testing</h2>

<div id="datasetCount"
class="result"></div>

<div id="scores"
class="result"></div>

<p class="muted">

SVM and Extra Trees recognize room categories.

Pollinations AI generates original images.

Training your classification models does not
increase the image-generation API quota.

</p>

</div>

</section>

<!-- ROOM RECOGNITION -->

<section id="recognition" class="panel">

<div class="card">

<h2>Room Recognition</h2>

<input type="file"
id="roomPhoto"
accept="image/jpeg,image/png,image/webp">

<button class="primary full"
onclick="predictRoom()">

Recognize Room

</button>

<div id="photoPreview"></div>

<div id="prediction"
class="result"></div>

</div>

</section>

<!-- BUDGET -->

<section id="budget" class="panel">

<div class="card">

<h2>Interior Design Budget</h2>

<div class="row">

<div>

<label>Length (metres)</label>

<input id="budgetLength"
type="number" value="5" min="0">

</div>

<div>

<label>Width (metres)</label>

<input id="budgetWidth"
type="number" value="4" min="0">

</div>

</div>

<label>Estimated cost per square metre (AED)</label>

<input id="budgetRate"
type="number" value="500" min="0">

<label>Available budget (AED)</label>

<input id="budgetCap"
type="number" value="15000" min="0">

<label>Contingency (%)</label>

<input id="budgetReserve"
type="number" value="10" min="0" max="100">

<button class="primary full"
onclick="calculateBudget()">

Calculate Budget

</button>

<div id="budgetResult"
class="result"></div>

</div>

</section>

<!-- FURNITURE LAYOUT -->

<section id="layout" class="panel">

<div class="card">

<h2>Furniture Layout Generator</h2>

<label>Room type</label>

<select id="layoutRoom">

<option>Bedroom</option>

<option>Living room</option>

<option>Kitchen</option>

<option>Bathroom</option>

<option>Dining room</option>

<option>Office</option>

</select>

<div class="row">

<div>

<label>Length (metres)</label>

<input id="layoutLength"
type="number" value="5" min="0.1">

</div>

<div>

<label>Width (metres)</label>

<input id="layoutWidth"
type="number" value="5" min="0.1">

</div>

</div>

<button class="primary full"
onclick="generateLayout()">

Generate Floor Plan

</button>

<div id="layoutResult"
class="result"></div>

<p class="muted">

Illustrative furniture arrangement.
Verify actual measurements and clearances.

</p>

</div>

</section>

<!-- GALLERY -->

<section id="gallery" class="panel">

<div class="card">

<h2>Generated Image Gallery</h2>

<div id="galleryGrid"></div>

</div>

</section>

<!-- API DIAGNOSTICS -->

<section id="settings" class="panel">

<div class="card">

<h2>Pollinations API Diagnostics</h2>

<div id="apiInformation"
class="result"></div>

<div id="diagnostics"
class="result">

No API errors recorded.

</div>

<p>

<a href="https://enter.pollinations.ai/"
target="_blank"
rel="noopener">

Pollinations Account & Pollen Balance

</a>

</p>

<p>

<a href="https://enter.pollinations.ai/keys"
target="_blank"
rel="noopener">

Manage API Keys

</a>

</p>

</div>

</section>

</main>

<script>

// ============================================================
// GLOBAL WEBSITE SETTINGS
// ============================================================

const $ = id =>
    document.getElementById(id);

let currentImage = "";

let chatHistory = [];

let lastUserMessage = "";

let generating = false;

const sleep = ms =>
    new Promise(
        resolve => setTimeout(resolve, ms)
    );

// ============================================================
// NAVIGATION
// ============================================================

function showPanel(id) {

    document.querySelectorAll(".panel")
        .forEach(panel => {

            panel.classList.remove("active");
        });

    $(id).classList.add("active");
}

// ============================================================
// API REQUEST HANDLER
// ============================================================

async function api(
    url,
    data,
    timeout = 15000
) {

    const controller = new AbortController();

    const timer = setTimeout(

        () => controller.abort(),

        timeout
    );

    try {

        const options = {

            method: "POST",

            signal: controller.signal
        };

        if (data instanceof FormData) {

            options.body = data;

        } else {

            options.headers = {

                "Content-Type": "application/json"
            };

            options.body = JSON.stringify(data);
        }

        const response = await fetch(

            url,

            options
        );

        const result = await response.json().catch(() => {

            throw new Error(

                "Server returned HTTP "
                + response.status
            );
        });

        if (

            url === "/api/generate"

            && response.status === 503

            && !data._free_retry

            && result.retry_free > 0

            && result.retry_free <= 60

        ) {

            return result;
        }

        if (!response.ok) {

            throw new Error(

                result.error

                || "Request failed."
            );
        }

        return result;

    } catch(error) {

        const message =

            error.name === "AbortError"

            ? "The server request timed out."

            : error.message;

        $("diagnostics").textContent =
            message;

        throw new Error(message);

    } finally {

        clearTimeout(timer);
    }
}

// ============================================================
// IMAGE GENERATION
// ============================================================

async function requestImage(
    prompt,
    onProgress,
    useStudioSettings = true
) {

    const data = {

        prompt: prompt,

        model: $("imageModel").value,

        ratio: $("ratio").value,

        fallback: $("fallback").checked,

        photorealistic:
            $("photorealistic").checked
    };

    if (useStudioSettings) {

        data.room = $("room").value;

        data.style = $("style").value;

        data.colour = $("colour").value;

        data.lighting = $("lighting").value;

        data.camera = $("camera").value;
    }

{% if hosted %}    const start = Date.now();

    let retryAt = 0;

    function tick() {

        const left = Math.ceil(

            (retryAt - Date.now()) / 1000
        );

        onProgress(

            (Date.now() - start) / 1000,

            left > 0

            ? "Pollinations is busy. One free retry in "
              + left + " seconds."

            : "Generating your image..."
        );
    }

    const clock = setInterval(

        tick,

        1000
    );

    try {

        let result = await api(

            "/api/generate",

            data,

            210000
        );

        if (result.retry_free) {

            retryAt =

                Date.now()

                + result.retry_free * 1000;

            tick();

            await sleep(

                result.retry_free * 1000
            );

            retryAt = 0;

            tick();

            result = await api(

                "/api/generate",

                {

                    ...data,

                    _free_retry: true
                },

                110000
            );
        }

        const bytes = Uint8Array.from(

            atob(result.png),

            c => c.charCodeAt(0)
        );

        const blob = new Blob(

            [bytes],

            {
                type: "image/png"
            }
        );

        delete result.png;

        result.url = URL.createObjectURL(
            blob
        );

        try {

            const cache = await caches.open(
                "afrah-gallery"
            );

            await cache.put(

                "/gallery/" + result.filename,

                new Response(blob)
            );

            for (
                const key of
                (await cache.keys()).slice(0, -100)
            ) {

                await cache.delete(key);
            }

        } catch {

            $("diagnostics").textContent =
                "Browser gallery storage is unavailable.";
        }

        return result;

    } finally {

        clearInterval(clock);
    }
}


{% else %}    const started = await api(

        "/api/generate",

        data,

        15000
    );

    const jobId = started.job_id;

    const begin = Date.now();

    while (
        Date.now() - begin < 220000
    ) {

        await sleep(1000);

        const controller =
            new AbortController();

        const timer = setTimeout(

            () => controller.abort(),

            5000
        );

        let job;

        try {

            const response = await fetch(

                "/api/job/" + jobId,

                {

                    signal: controller.signal,

                    cache: "no-store"
                }
            );

            job = await response.json();

            if (!response.ok) {

                throw new Error(

                    job.error

                    || "Job status failed."
                );
            }

        } finally {

            clearTimeout(timer);
        }

        if (job.status === "completed") {

            return job.result;
        }

        if (job.status === "failed") {

            throw new Error(job.error);
        }

        onProgress(

            job.elapsed,

            job.message

            || "Generating your image..."
        );
    }

    throw new Error(

        "The website stopped waiting. "
        + "The provider may still be processing "
        + "your request. Check the gallery and "
        + "terminal before trying again."
    );
}

// ============================================================
// LOADING ANIMATION
// ============================================================

{% endif %}function showLoading() {

    const loading =
        document.createElement("div");

    loading.className = "loading";

    const spinner =
        document.createElement("div");

    spinner.className = "spinner";

    const heading =
        document.createElement("h2");

    heading.textContent =
        "Creating your design";

    const timer =
        document.createElement("div");

    timer.className = "timer";

    timer.id = "generationTimer";

    timer.textContent = "0s";

    const description =
        document.createElement("div");

    description.className = "muted";

    description.id = "generationMessage";

    description.textContent =
        "Connecting to Pollinations AI...";

    loading.append(

        spinner,

        heading,

        timer,

        description
    );

    $("imageContainer").replaceChildren(
        loading
    );
}


function updateProgress(
    seconds,
    message
) {

    const timer = $("generationTimer");

    if (timer) {

        timer.textContent =
            Math.floor(seconds) + "s";
    }

    const description =
        $("generationMessage");

    if (description) {

        description.textContent = message;
    }

    $("status").textContent =

        message

        + "\nElapsed time: "

        + Math.floor(seconds)

        + " seconds";
}

// ============================================================
// GENERATE AND DISPLAY IMAGE
// ============================================================

async function generateImage() {

    const prompt =
        $("imagePrompt").value.trim();

    if (!prompt) {

        $("status").textContent =
            "Please describe your image.";

        return;
    }

    if (generating) {

        return;
    }

    if (!confirm(

        "Generate an image using Pollinations AI? "
        + "This may consume Pollen balance."

    )) {

        return;
    }

    generating = true;

    const button = $("generateButton");

    button.disabled = true;

    button.textContent = "Generating...";

    $("openImageButton").disabled = true;

    $("copyImageButton").disabled = true;

    $("status").className = "result";

    showLoading();

    try {

        const result = await requestImage(

            prompt,

            updateProgress
        );

        const image = new Image();

        image.alt = prompt;

        await new Promise(

            (resolve, reject) => {

                const timer = setTimeout(

                    () => reject(
                        new Error(
                            "Image display timed out."
                        )
                    ),

                    15000
                );

                image.onload = () => {

                    clearTimeout(timer);

                    resolve();
                };

                image.onerror = () => {

                    clearTimeout(timer);

                    reject(

                        new Error(
                            "Image could not be displayed."
                        )
                    );
                };

                image.src = result.url;
            }
        );

        $("imageContainer").replaceChildren(
            image
        );

        currentImage = result.url;

        $("openImageButton").disabled = false;

        $("copyImageButton").disabled = false;

        $("promptResult").textContent =
            result.prompt;

        $("status").className =
            "result success";

        $("status").textContent =

            "Image generated successfully!\n"

            + "Generation time: "

            + result.elapsed

            + " seconds\n"

            + "Resolution: "

            + result.width

            + " x "

            + result.height

            + "\nProvider: "

            + result.provider

            + "\nModel: "

            + result.model;

    } catch(error) {

        $("status").className =
            "result error";

        $("status").textContent =
            error.message;

        $("diagnostics").textContent =
            error.message;

        const placeholder =
            document.createElement("div");

        placeholder.className =
            "placeholder error";

        placeholder.textContent =

            "Image generation failed. "
            + "Check the error details.";

        $("imageContainer").replaceChildren(
            placeholder
        );

    } finally {

        generating = false;

        button.disabled = false;

        button.textContent =
            "Generate AI Image";
    }
}

// ============================================================
// IMAGE COPY
// ============================================================

function openFullImage() {

    if (currentImage) {

        window.open(

            currentImage,

            "_blank",

            "noopener"
        );
    }
}


async function copyImage() {

    if (!currentImage) {

        return;
    }

    try {

        const response = await fetch(
            currentImage
        );

        const blob = await response.blob();

        await navigator.clipboard.write([

            new ClipboardItem({

                "image/png": blob
            })
        ]);

        $("status").textContent =
            "Image copied successfully.";

    } catch(error) {

        $("status").textContent =

            "Clipboard unavailable. "
            + "Open the full image and "
            + "right-click Copy Image.";
    }
}

// ============================================================
// AI CHAT
// ============================================================

function addMessage(
    role,
    text
) {

    const element =
        document.createElement("div");

    element.className =
        "message " + role;

    element.textContent = text;

    $("chatMessages").appendChild(
        element
    );

    $("chatMessages").scrollTop =
        $("chatMessages").scrollHeight;

    return element;
}


function isImageRequest(message) {

    return /^(please\s+)?(generate|create|draw|render|make|show|design)\b/i
        .test(message)

        && /\b(image|picture|photo|render|illustration|bedroom|kitchen|living room|interior|bathroom|garden|villa|house)\b/i
        .test(message);
}


async function sendChat(
    forceImage = false
) {

    const message =

        $("chatInput").value.trim()

        || (
            forceImage
            ? lastUserMessage
            : ""
        );

    if (!message) {

        return;
    }

    const button = $("chatButton");

    if (button.disabled) {

        return;
    }

    const imageRequest =

        forceImage

        || isImageRequest(message);

    if (imageRequest) {

        if (generating) {

            alert(
                "An image is already generating."
            );

            return;
        }

        if (!confirm(

            "Generate an image using Pollinations? "
            + "Pollen charges may apply."

        )) {

            return;
        }

        generating = true;
    }

    button.disabled = true;

    lastUserMessage = message;

    addMessage(
        "user",
        message
    );

    $("chatInput").value = "";

    const loading = addMessage(

        "assistant",

        imageRequest

        ? "Generating your image..."

        : "Thinking..."
    );

    try {

        if (imageRequest) {

            const result = await requestImage(

                message,

                (seconds, status) => {

                    loading.textContent =

                        status

                        + "\nElapsed: "

                        + Math.floor(seconds)

                        + " seconds";
                },

                false
            );

            loading.textContent =

                "Here is your generated image.\n"

                + "Generation time: "

                + result.elapsed

                + " seconds.";

            const image = new Image();

            image.src = result.url;

            image.alt = message;

            image.onerror = () => {

                loading.append(
                    "\nImage display failed."
                );
            };

            loading.appendChild(image);

            const link =
                document.createElement("a");

            link.href = result.url;

            link.target = "_blank";

            link.rel = "noopener";

            link.textContent =
                "Open full image";

            loading.appendChild(link);

            currentImage = result.url;

            chatHistory.push({

                role: "user",

                content: message
            });

            chatHistory.push({

                role: "assistant",

                content:
                    "Image generated successfully."
            });

        } else {

            const result = await api(

                "/api/chat",

                {

                    message: message,

                    history: chatHistory
                },

                105000
            );

            loading.textContent =
                result.answer;

            chatHistory.push({

                role: "user",

                content: message
            });

            chatHistory.push({

                role: "assistant",

                content: result.answer
            });
        }

    } catch(error) {

        loading.textContent =
            error.message;

        $("diagnostics").textContent =
            error.message;

    } finally {

        button.disabled = false;

        if (imageRequest) {

            generating = false;
        }

        $("chatMessages").scrollTop =
            $("chatMessages").scrollHeight;
    }
}


function clearChat() {

    if ($("chatButton").disabled) {

        return;
    }

    chatHistory = [];

    lastUserMessage = "";

    $("chatMessages").replaceChildren();

    addMessage(

        "assistant",

        "How can I help with your design?"
    );
}

// ============================================================
// ROOM RECOGNITION
// ============================================================

async function predictRoom() {

    const file = $("roomPhoto").files[0];

    if (!file) {

        $("prediction").textContent =
            "Please select an image.";

        return;
    }

    const image = new Image();

    const url =
        URL.createObjectURL(file);

    image.onload = () =>
        URL.revokeObjectURL(url);

    image.onerror = () =>
        URL.revokeObjectURL(url);

    image.src = url;

    image.style.width = "100%";

    image.style.maxWidth = "400px";

    image.style.marginTop = "20px";

    image.style.borderRadius = "12px";

    $("photoPreview").replaceChildren(
        image
    );

    const form = new FormData();

    form.append(
        "image",
        file
    );

    $("prediction").textContent =
        "Analyzing image...";

    try {

        const result = await api(

            "/api/predict",

            form,

            30000
        );

        $("prediction").textContent =

            Object.entries(result)

            .map(([model, details]) =>

                model

                + "\nRoom: "

                + details.room

                + "\nEstimated confidence: "

                + details.confidence

                + "%"
            ).join("\n\n");

    } catch(error) {

        $("prediction").textContent =
            error.message;
    }
}

// ============================================================
// BUDGET CALCULATOR
// ============================================================

async function calculateBudget() {

    try {

        const result = await api(

            "/api/budget",

            {

                length:
                    $("budgetLength").value,

                width:
                    $("budgetWidth").value,

                rate:
                    $("budgetRate").value,

                budget:
                    $("budgetCap").value,

                reserve:
                    $("budgetReserve").value
            }
        );

        const money = number =>

            "AED "

            + number.toLocaleString(

                "en-AE",

                {

                    minimumFractionDigits: 2,

                    maximumFractionDigits: 2
                }
            );

        $("budgetResult").textContent =

            "Room area: "

            + result.area

            + " m²\n\n"

            + "Base cost: "

            + money(result.base_cost)

            + "\nContingency: "

            + money(result.contingency)

            + "\nTotal estimated cost: "

            + money(result.total)

            + "\n"

            + (

                result.remaining >= 0

                ? "Remaining budget: "

                : "Over budget: "
            )

            + money(
                Math.abs(result.remaining)
            );

    } catch(error) {

        $("budgetResult").textContent =
            error.message;
    }
}

// ============================================================
// FURNITURE LAYOUT
// ============================================================

async function generateLayout() {

    try {

        const result = await api(

            "/api/layout",

            {

                room:
                    $("layoutRoom").value,

                length:
                    $("layoutLength").value,

                width:
                    $("layoutWidth").value
            }
        );

        const ns =
            "http://www.w3.org/2000/svg";

        const svg =
            document.createElementNS(
                ns,
                "svg"
            );

        svg.setAttribute(

            "viewBox",

            `0 0 ${result.length} ${result.width}`
        );

        const floor =
            document.createElementNS(
                ns,
                "rect"
            );

        floor.setAttribute(
            "width",
            result.length
        );

        floor.setAttribute(
            "height",
            result.width
        );

        floor.setAttribute(
            "fill",
            "#d6cfbd"
        );

        svg.appendChild(floor);

        result.items.forEach(item => {

            const rect =
                document.createElementNS(
                    ns,
                    "rect"
                );

            rect.setAttribute(
                "x",
                item.x
            );

            rect.setAttribute(
                "y",
                item.y
            );

            rect.setAttribute(
                "width",
                item.width
            );

            rect.setAttribute(
                "height",
                item.height
            );

            rect.setAttribute(
                "fill",
                "#486952"
            );

            rect.setAttribute(
                "rx",
                "0.05"
            );

            svg.appendChild(rect);

            const text =
                document.createElementNS(
                    ns,
                    "text"
                );

            text.setAttribute(

                "x",

                item.x + item.width / 2
            );

            text.setAttribute(

                "y",

                item.y + item.height / 2
            );

            text.setAttribute(
                "text-anchor",
                "middle"
            );

            text.setAttribute(
                "dominant-baseline",
                "middle"
            );

            text.setAttribute(
                "font-size",
                "0.14"
            );

            text.setAttribute(
                "fill",
                "white"
            );

            text.textContent = item.name;

            svg.appendChild(text);
        });

        $("layoutResult").replaceChildren(
            svg
        );

    } catch(error) {

        $("layoutResult").textContent =
            error.message;
    }
}

// ============================================================
// IMAGE GALLERY
// ============================================================

async function loadGallery() {

    try {

        const response = await fetch(
            "/api/gallery"
        );

        const images =
            await response.json();

        {% if hosted %}for (
            const img of
            $("galleryGrid").querySelectorAll("img")
        ) {

            URL.revokeObjectURL(img.src);
        }

        if (window.caches) {

            const cache = await caches.open(
                "afrah-gallery"
            );

            for (
                const key of
                (await cache.keys()).reverse()
            ) {

                const file = await cache.match(
                    key
                );

                if (file) {

                    images.push({

                        url: URL.createObjectURL(
                            await file.blob()
                        ),

                        filename:
                            key.url.split("/").pop()
                    });
                }
            }
        }

        $("galleryGrid").replaceChildren();{% else %}$("galleryGrid").replaceChildren();{% endif %}

        if (!images.length) {

            $("galleryGrid").textContent =
                "No generated images yet.";

            return;
        }

        images.forEach(item => {

            const link =
                document.createElement("a");

            link.href = item.url;

            link.target = "_blank";

            link.rel = "noopener";

            const image = new Image();

            image.src = item.url;

            image.alt = item.filename;

            image.loading = "lazy";

            link.appendChild(image);

            $("galleryGrid").appendChild(
                link
            );
        });

    } catch(error) {

        $("galleryGrid").textContent =
            error.message;
    }
}

// ============================================================
// WEBSITE INITIALIZATION
// ============================================================

async function initialize() {

    try {

        const response = await fetch(
            "/api/config"
        );

        const config =
            await response.json();

        $("connection").textContent =

            config.key_loaded

            ? "Pollinations API Key Loaded"

            : "Public Fallback Mode";

        $("apiInformation").textContent =

            "Provider: "

            + config.provider

            + "\nAPI key loaded: "

            + (config.key_loaded ? "Yes" : "No")

            + "\nImage model: "

            + config.image_model

            + "\nChat model: "

            + config.text_model

            + "\nRead timeout: "

            + config.timeout

            + " seconds"

            + "\nAuthentication and balance "
            + "are checked during requests.";

        $("datasetCount").textContent =

            "Dataset photos: "

            + config.dataset

            + "\nCaption files: "

            + config.captions;

        const scores =
            Object.entries(config.scores);

        if (!scores.length) {

            $("scores").textContent =

                "No trained models found.\n"

                + "Run AfrahPollinations.py --train";

        } else {

            $("scores").textContent =

                scores.map(([model, metrics]) =>

                    model

                    + "\n"

                    + Object.entries(metrics)

                    .map(([key, value]) =>

                        key.toUpperCase()

                        + ": "

                        + value

                        + "%"
                    ).join("\n")

                ).join("\n\n");
        }

    } catch(error) {

        $("connection").textContent =
            "Server connection failed.";
    }
}

initialize();

</script>

</body>

</html>
"""

# ============================================================
# APPLICATION STARTUP
# ============================================================

def main():

    print("\n" + "=" * 65)

    print("AFRAH STUDIO AI")

    print("VERSION 6.0")

    print("POLLINATIONS AI EDITION")

    print("Running file:", Path(__file__).resolve())

    print("=" * 65)

    if "--train-only" not in sys.argv:

        connect_pollinations()

    load_dataset()

    if (

        "--train" in sys.argv

        or "--train-only" in sys.argv

    ):

        train_models()

    else:

        load_models()

    if "--train-only" in sys.argv:

        return

    url = f"http://{HOST}:{PORT}"

    print("\n" + "=" * 65)

    print("AFRAH STUDIO AI IS READY")

    print("Provider: Pollinations AI")

    print("Image model:", IMAGE_MODEL)

    print("Website:", url)

    print("Press CTRL+C to stop.")

    print("=" * 65)

    timer = threading.Timer(

        1.5,

        lambda: webbrowser.open(url)
    )

    timer.daemon = True

    timer.start()

    app.run(

        host=HOST,

        port=PORT,

        debug=False,

        threaded=True,

        use_reloader=False
    )


if not AFRAH_HOSTED:

    main()
