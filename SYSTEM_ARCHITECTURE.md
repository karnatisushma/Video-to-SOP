# VIDEO-TO-SOP SYSTEM ARCHITECTURE

## 📐 HIGH-LEVEL ARCHITECTURE DIAGRAM

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           CLIENT (BROWSER)                               │
│  ┌────────────────────────────────────────────────────────────────┐    │
│  │  public_projects.html + public_project.js + TailwindCSS         │    │
│  │  • Drag & Drop Upload UI                                        │    │
│  │  • Real-time Progress Tracker (7 stages)                        │    │
│  │  • Live Log Streaming Console                                   │    │
│  │  • Download Manager                                             │    │
│  └──────────────────┬───────────────────────────────────────────────┘    │
└────────────────────┼────────────────────────────────────────────────────┘
                     │
                     │ HTTPS Requests
                     │
┌────────────────────▼────────────────────────────────────────────────────┐
│                     FLASK WEB SERVER (main.py)                           │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  ROUTES:                                                          │  │
│  │  • GET  /                        → Render UI                     │  │
│  │  • POST /get_upload_url          → Generate GCS signed URL       │  │
│  │  • POST /process_video           → Orchestrate processing        │  │
│  │  • GET  /download_report/<path>  → Serve document                │  │
│  │  • GET  /get_processing_logs     → Stream real-time logs         │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                                                                           │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  MIDDLEWARE & UTILITIES:                                          │  │
│  │  • CORS Handler (Flask-CORS)                                     │  │
│  │  • Request Logger with unique IDs                                │  │
│  │  • Thread-safe log collection (deque)                            │  │
│  │  • File cleanup scheduler                                        │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└───────┬───────────────┬────────────────┬────────────────┬──────────────┘
        │               │                │                │
        │               │                │                │
┌───────▼────┐  ┌──────▼─────┐  ┌───────▼──────┐  ┌─────▼──────────┐
│   GCP      │  │  GEMINI    │  │ LANGUAGETOOL │  │   EXTERNAL     │
│  STORAGE   │  │  AI API    │  │     API      │  │   SERVICES     │
└────────────┘  └────────────┘  └──────────────┘  └────────────────┘
```

---

## 🏗️ MODULAR SERVICE ARCHITECTURE

```
PROJECT ROOT
│
├── main.py                      # Flask Application Entry Point
│   ├── Route Handlers
│   ├── CORS Configuration
│   ├── Logging Infrastructure
│   └── GCS Bucket Initialization
│
├── services/                    # Modular Processing Services
│   │
│   ├── gcp_auth.py             # ← AUTHENTICATION LAYER
│   │   ├── get_credentials()        • Service account JSON loading
│   │   ├── initialize_storage_client() • GCS client creation
│   │   └── initialize_bucket()      • CORS policy setup
│   │
│   ├── clips.py                # ← VIDEO SPLITTING SERVICE
│   │   └── split_video()            • FFmpeg subprocess management
│   │                                • Stream clips to GCS
│   │                                • Generate signed URLs
│   │
│   ├── full_video_analysis.py  # ← FULL VIDEO AI ANALYSIS
│   │   └── analyze_video()          • Download video temporarily
│   │                                • Upload to Gemini File API
│   │                                • Submit analysis prompt
│   │                                • Return structured results
│   │
│   ├── step_by_step_response.py # ← CLIP-LEVEL ANALYSIS
│   │   ├── analyze_video_from_url() • Single clip processing
│   │   └── process_all_videos()     • Batch clip processing
│   │                                • Maintain step sequence
│   │
│   ├── two_api.py              # ← INTELLIGENT MERGING SERVICE
│   │   ├── combine_json_data()      • Merge analysis results
│   │   ├── get_combined_steps()     • Prompt Gemini for refinement
│   │   └── clean_and_structure()    • Parse and format output
│   │
│   ├── capture_screenshots.py  # ← SCREENSHOT EXTRACTION
│   │   └── capture_screenshots_from_urls()
│   │                                • OpenCV frame extraction
│   │                                • Perceptual hashing
│   │                                • Deduplication logic
│   │                                • Upload to GCS
│   │
│   └── Pdf_maker.py            # ← DOCUMENT GENERATION
│       ├── create_word_document()   • python-docx generation
│       ├── update_toc()             • Win32 COM automation
│       └── cleanup_temp_files()     • Resource management
│
├── templates/                   # HTML Templates
│   └── public_projects.html         • Main UI template
│
├── static/                      # Frontend Assets
│   ├── js/
│   │   └── public_project.js        • Client-side logic
│   ├── css/
│   │   └── public_projects.css      • Styling
│   └── images/                      • Logo assets
│
├── credentials/                 # GCP Authentication
│   └── aiapplication-*.json         • Service account key
│
├── Dockerfile                   # Container Configuration
├── requirements.txt             # Python Dependencies
└── README.md                    # Project Documentation
```

---

## 🔄 DETAILED REQUEST FLOW

### **Phase 1: Upload Initialization**

```
┌─────────┐
│ Browser │
└────┬────┘
     │ 1. POST /get_upload_url (filename)
     ▼
┌─────────────┐
│ Flask Server │
└─────┬───────┘
      │ 2. Generate unique job ID (UUID)
      │ 3. Create blob path: jobs/{uuid}/input/{filename}
      ▼
┌──────────────┐
│  GCS Bucket  │
└──────┬───────┘
       │ 4. Generate resumable signed URL (3-hour expiry)
       │ 5. Return: { upload_url, blob_path }
       ▼
   ┌─────────┐
   │ Browser │ (stores blob_path for later)
   └─────────┘
```

### **Phase 2: Direct Upload to Cloud**

```
┌─────────┐
│ Browser │
└────┬────┘
     │ 1. PUT request to signed URL
     │    Headers: { Content-Type: video/mp4 }
     │    Body: video file (streaming chunks)
     │
     │ 2. XHR progress event every 8KB
     │    Update progress bar: (loaded/total)*100
     ▼
┌──────────────┐
│  GCS Bucket  │ (video stored in jobs/{uuid}/input/)
└──────────────┘
```

### **Phase 3: Processing Pipeline**

```
┌─────────┐
│ Browser │
└────┬────┘
     │ POST /process_video
     │ Body: { blob_path, title, request_id }
     ▼
┌──────────────────────────────────────────────────────────────────────┐
│                     FLASK ORCHESTRATOR                                │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  STEP 1: Get Video Duration                                          │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │ • Generate signed URL for video                           │       │
│  │ • Download first 10MB (metadata only)                     │       │
│  │ • MoviePy: get duration                                   │       │
│  │ • Delete temp file                                        │       │
│  └──────────────────────────────────────────────────────────┘       │
│                          │                                            │
│                          ▼                                            │
│  STEP 2: Split Video                                                 │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │ services/clips.py                                         │       │
│  │ ───────────────────                                       │       │
│  │ • Calculate: num_clips = ceil(duration / clip_length)    │       │
│  │ • For each clip:                                          │       │
│  │   ├─ FFmpeg: trim video from start_time to end_time      │       │
│  │   ├─ Stream output to memory (pipe:1)                    │       │
│  │   ├─ Upload bytes to GCS: jobs/{uuid}/clips/clip_N.mp4   │       │
│  │   └─ Generate signed URL (3-hour expiry)                 │       │
│  │ • Return: [clip_url_1, clip_url_2, ...]                  │       │
│  └──────────────────────────────────────────────────────────┘       │
│                          │                                            │
│                          ▼                                            │
│  STEP 3: Full Video Analysis                                         │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │ services/full_video_analysis.py                           │       │
│  │ ───────────────────────────────                           │       │
│  │ • Download video to temp file (streaming)                │       │
│  │ • Upload to Gemini File API                              │       │
│  │ • Poll until state = ACTIVE                              │       │
│  │ • Submit prompt: "Analyze video for content/context"     │       │
│  │ • gemini_model.run(prompt, videos=[file])                │       │
│  │ • Return: { response: "detailed summary..." }            │       │
│  └──────────────────────────────────────────────────────────┘       │
│                          │                                            │
│                          ▼                                            │
│  STEP 4: Process Each Clip                                           │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │ services/step_by_step_response.py                         │       │
│  │ ──────────────────────────────────                        │       │
│  │ • For each clip_url:                                      │       │
│  │   ├─ Download clip to temp file                          │       │
│  │   ├─ Upload to Gemini File API                           │       │
│  │   ├─ Submit prompt: "Step {N}: summary"                  │       │
│  │   └─ Collect response                                    │       │
│  │ • Return: { steps: ["Step 1: ...", "Step 2: ..."] }      │       │
│  └──────────────────────────────────────────────────────────┘       │
│                          │                                            │
│                          ▼                                            │
│  STEP 5: Merge & Refine                                              │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │ services/two_api.py                                       │       │
│  │ ───────────────────                                       │       │
│  │ • Combine: full_analysis + step_by_step                  │       │
│  │ • Submit to Gemini:                                       │       │
│  │   "Merge into exactly {N} steps with:                    │       │
│  │    - Present tense, active voice                         │       │
│  │    - Direct instructions (click, open)                   │       │
│  │    - No 'user locates' phrases"                          │       │
│  │ • Parse JSON response: { clip1: "...", clip2: "..." }    │       │
│  │ • Return: dict of refined steps                          │       │
│  └──────────────────────────────────────────────────────────┘       │
│                          │                                            │
│                          ▼                                            │
│  STEP 6: Grammar Correction                                          │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │ LanguageTool API                                          │       │
│  │ ────────────────                                          │       │
│  │ • For each step description:                             │       │
│  │   ├─ POST to LanguageTool API                            │       │
│  │   ├─ Receive list of corrections (offset-based)          │       │
│  │   ├─ Apply replacements from end to start               │       │
│  │   └─ Update description                                  │       │
│  │ • Return: corrected_steps dict                           │       │
│  └──────────────────────────────────────────────────────────┘       │
│                          │                                            │
│                          ▼                                            │
│  STEP 7: Capture Screenshots                                         │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │ services/capture_screenshots.py                           │       │
│  │ ───────────────────────────────                           │       │
│  │ • For each clip_url:                                      │       │
│  │   ├─ Download clip to temp file                          │       │
│  │   ├─ OpenCV: open video                                  │       │
│  │   ├─ Get frame_count                                     │       │
│  │   ├─ Calculate frames: [15%, 45%, 70%, 90%]             │       │
│  │   ├─ For each frame:                                     │       │
│  │   │   ├─ Extract frame with cv2.read()                   │       │
│  │   │   ├─ Save to temp .jpg                               │       │
│  │   │   ├─ Calculate perceptual hash (imagehash)           │       │
│  │   │   ├─ Skip if duplicate (hash distance < 2)           │       │
│  │   │   ├─ Upload to GCS: jobs/{uuid}/screenshots/         │       │
│  │   │   └─ Delete temp .jpg                                │       │
│  │   └─ Delete temp clip                                    │       │
│  │ • Return: [gcs_path_1, gcs_path_2, ...]                  │       │
│  └──────────────────────────────────────────────────────────┘       │
│                          │                                            │
│                          ▼                                            │
│  STEP 8: Generate Document                                           │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │ services/Pdf_maker.py                                     │       │
│  │ ─────────────────────                                     │       │
│  │ • Create Document() instance                             │       │
│  │ • Add title (Heading 1)                                  │       │
│  │ • Insert TOC placeholder (XML field codes)               │       │
│  │ • Add page break                                         │       │
│  │ • For each step:                                         │       │
│  │   ├─ Add heading (Level 2): "Step N"                    │       │
│  │   ├─ Add paragraph: description                         │       │
│  │   ├─ Download screenshots from GCS                      │       │
│  │   └─ Insert images (5" x 3.5")                          │       │
│  │ • Save to: static/temp_reports/{title}-SOP.docx          │       │
│  │ • Win32 COM: Update TOC fields with page numbers         │       │
│  │ • Upload to GCS: jobs/{uuid}/output/{title}-SOP.docx     │       │
│  │ • Delete local file                                      │       │
│  │ • Return: local_path                                     │       │
│  └──────────────────────────────────────────────────────────┘       │
│                          │                                            │
│                          ▼                                            │
│  STEP 9: Return Download Link                                        │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │ • Generate signed URL (1-hour expiry)                    │       │
│  │ • Return JSON:                                           │       │
│  │   {                                                      │       │
│  │     success: true,                                       │       │
│  │     report_url: "https://storage.googleapis.com/...",   │       │
│  │     report_blob_path: "jobs/{uuid}/output/..."          │       │
│  │   }                                                      │       │
│  └──────────────────────────────────────────────────────────┘       │
│                          │                                            │
└──────────────────────────┼────────────────────────────────────────────┘
                           ▼
                    ┌─────────┐
                    │ Browser │ (displays download button)
                    └─────────┘
```

---

## 🔐 AUTHENTICATION & SECURITY FLOW

```
┌───────────────────────────────────────────────────────────────┐
│                   GCP SERVICE ACCOUNT                          │
├───────────────────────────────────────────────────────────────┤
│                                                                │
│  credentials/aiapplication-452109-*.json                      │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ {                                                       │  │
│  │   "type": "service_account",                           │  │
│  │   "project_id": "aiapplication-452109",                │  │
│  │   "private_key_id": "...",                             │  │
│  │   "private_key": "-----BEGIN PRIVATE KEY-----...",     │  │
│  │   "client_email": "...@....iam.gserviceaccount.com",   │  │
│  │   "client_id": "...",                                  │  │
│  │   ...                                                  │  │
│  │ }                                                       │  │
│  └────────────────────────────────────────────────────────┘  │
│                          │                                    │
│                          ▼                                    │
│  services/gcp_auth.py                                         │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ credentials = service_account.Credentials              │  │
│  │   .from_service_account_file(json_path)                │  │
│  │                                                         │  │
│  │ storage_client = storage.Client(                       │  │
│  │   credentials=credentials,                             │  │
│  │   project=credentials.project_id                       │  │
│  │ )                                                       │  │
│  └────────────────────────────────────────────────────────┘  │
│                          │                                    │
└──────────────────────────┼────────────────────────────────────┘
                           ▼
              ┌─────────────────────────┐
              │ AUTHENTICATED GCS CLIENT │
              └─────────────────────────┘
                           │
           ┌───────────────┼───────────────┐
           │               │               │
           ▼               ▼               ▼
      ┌────────┐    ┌───────────┐   ┌──────────┐
      │ Upload │    │  Download │   │  Delete  │
      │ Files  │    │   Files   │   │  Files   │
      └────────┘    └───────────┘   └──────────┘
```

### **Signed URL Generation:**

```
┌────────────────────────────────────────────────────────┐
│  blob.generate_signed_url(                             │
│    version="v4",              # Latest signing version │
│    expiration=timedelta(hours=1),  # Time-limited     │
│    method="GET"/"PUT",        # HTTP method           │
│    content_type="video/mp4"   # MIME type             │
│  )                                                     │
│                                                        │
│  Returns:                                              │
│  https://storage.googleapis.com/bucket/path            │
│    ?X-Goog-Algorithm=GOOG4-RSA-SHA256                 │
│    &X-Goog-Credential=...                             │
│    &X-Goog-Date=20250118T120000Z                      │
│    &X-Goog-Expires=3600                               │
│    &X-Goog-SignedHeaders=host                         │
│    &X-Goog-Signature=...                              │
└────────────────────────────────────────────────────────┘
```

---

## 🔄 REAL-TIME LOGGING SYSTEM

```
┌─────────────────────────────────────────────────────────────┐
│                    LOGGING ARCHITECTURE                      │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Request arrives with unique ID: req_1705574400_xyz123      │
│                          │                                   │
│                          ▼                                   │
│  ┌───────────────────────────────────────────────────┐     │
│  │ RequestAwareLogger (Wrapper)                      │     │
│  │ ─────────────────────────────────────             │     │
│  │ def info(msg):                                    │     │
│  │   app_logger.info(msg)          # Python logging  │     │
│  │   capture_log(request_id, msg)  # Our system     │     │
│  └───────────────┬───────────────────────────────────┘     │
│                  │                                          │
│                  ▼                                          │
│  ┌───────────────────────────────────────────────────┐     │
│  │ processing_logs = {}           # Global dict      │     │
│  │ log_lock = threading.Lock()    # Thread-safe      │     │
│  │                                                    │     │
│  │ processing_logs[request_id] = deque(maxlen=100)   │     │
│  │   ├─ { timestamp, message, level, is_first_batch }│     │
│  │   ├─ { timestamp, message, level, is_first_batch }│     │
│  │   └─ ...                                          │     │
│  └───────────────┬───────────────────────────────────┘     │
│                  │                                          │
└──────────────────┼──────────────────────────────────────────┘
                   │
                   │ Polling every 2 seconds
                   ▼
         ┌──────────────────────┐
         │ Frontend JavaScript   │
         │ ─────────────────────│
         │ setInterval(() => {   │
         │   fetch('/get_logs') │
         │   .then(updateUI)    │
         │ }, 2000)             │
         └──────────────────────┘
```

---

## 🎨 FRONTEND ARCHITECTURE

```
┌────────────────────────────────────────────────────────────┐
│                   public_projects.html                      │
├────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────────────────────────────────────────┐  │
│  │ UPLOAD SECTION                                      │  │
│  │ ────────────────                                    │  │
│  │ • Title input field                                 │  │
│  │ • Drag & Drop zone with event listeners:           │  │
│  │   ├─ dragenter → add hover styles                  │  │
│  │   ├─ dragover → show drop indicator                │  │
│  │   ├─ dragleave → remove styles                     │  │
│  │   └─ drop → process file                           │  │
│  │ • File input (hidden, triggered by label)          │  │
│  │ • Submit button                                     │  │
│  └─────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐  │
│  │ PROGRESS SECTION (initially hidden)                 │  │
│  │ ──────────────────────────────                      │  │
│  │ • Progress bar (0-100%)                             │  │
│  │ • Current step text                                 │  │
│  │ • Visual step indicators (7 circles)                │  │
│  │ • Log console with scrolling                        │  │
│  └─────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐  │
│  │ RESULTS SECTION (shown on completion)               │  │
│  │ ─────────────────────────────────                   │  │
│  │ • Success message                                   │  │
│  │ • Download button with report_blob_path            │  │
│  └─────────────────────────────────────────────────────┘  │
│                                                             │
└────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────┐
│                   public_project.js                         │
├────────────────────────────────────────────────────────────┤
│                                                             │
│  KEY FUNCTIONS:                                             │
│  ───────────────                                            │
│                                                             │
│  1. preventDefaults(e)                                      │
│     └─ Stop default drag/drop behavior                     │
│                                                             │
│  2. updateDropZoneText(message)                             │
│     └─ Show selected filename & size                       │
│                                                             │
│  3. handleFileSelect(event)                                 │
│     └─ Process file input change                           │
│                                                             │
│  4. getResumableUrl(filename)                               │
│     └─ POST /get_upload_url                                │
│     └─ Returns: { upload_url, blob_path }                  │
│                                                             │
│  5. uploadFileToGCSWithProgress(file, url)                  │
│     ├─ Create XMLHttpRequest                               │
│     ├─ Attach progress listener                            │
│     ├─ PUT file to signed URL                              │
│     └─ Update progress bar in real-time                    │
│                                                             │
│  6. startLogPolling()                                       │
│     └─ setInterval(fetchProcessingLogs, 2000)              │
│                                                             │
│  7. fetchProcessingLogs()                                   │
│     ├─ GET /get_processing_logs?request_id=...             │
│     ├─ Update logs display                                 │
│     └─ Update progress step                                │
│                                                             │
│  8. updateProgressStep(step)                                │
│     ├─ Map step name to index (1-7)                        │
│     ├─ Update progress bar percentage                      │
│     ├─ Mark completed/active/pending steps                 │
│     └─ Update step text                                    │
│                                                             │
│  9. addLogEntry(message, level, timestamp)                  │
│     ├─ Create log div with formatting                      │
│     ├─ Append to logs container                            │
│     └─ Auto-scroll to bottom                               │
│                                                             │
│  10. Form submission handler                                │
│      ├─ Validate inputs                                    │
│      ├─ Generate request_id                                │
│      ├─ Get upload URL                                     │
│      ├─ Upload to GCS                                      │
│      ├─ Start processing                                   │
│      ├─ Poll for logs                                      │
│      └─ Show download button on success                    │
│                                                             │
└────────────────────────────────────────────────────────────┘
```

---

## 🐳 DOCKER CONTAINER STRUCTURE

```
┌─────────────────────────────────────────────────────────────┐
│                    DOCKER IMAGE LAYERS                       │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  BASE: python:3.9-slim                                       │
│  ├─ Minimal Debian-based Python image                       │
│  └─ Size: ~50MB                                             │
│                     │                                        │
│                     ▼                                        │
│  SYSTEM DEPENDENCIES:                                        │
│  ├─ ffmpeg          # Video processing                      │
│  ├─ libsm6          # OpenCV dependencies                   │
│  ├─ libxext6        # X11 extensions                        │
│  └─ libgl1-mesa-glx # OpenGL support                        │
│                     │                                        │
│                     ▼                                        │
│  PYTHON PACKAGES (requirements.txt):                         │
│  ├─ Flask, Flask-CORS                                       │
│  ├─ google-cloud-storage, google-api-core                   │
│  ├─ opencv-python, pillow, imagehash                        │
│  ├─ moviepy, python-docx                                    │
│  ├─ pywin32 (for COM automation)                            │
│  └─ phidata, google-generativeai                            │
│                     │                                        │
│                     ▼                                        │
│  APPLICATION CODE:                                           │
│  /app/                                                       │
│   ├─ main.py                                                │
│   ├─ services/                                              │
│   ├─ templates/                                             │
│   ├─ static/                                                │
│   └─ credentials/ (mounted as volume)                       │
│                     │                                        │
│                     ▼                                        │
│  RUNTIME:                                                    │
│  CMD ["python", "main.py"]                                   │
│  ├─ Binds to 0.0.0.0:8000                                   │
│  └─ Environment: production                                 │
│                                                              │
└─────────────────────────────────────────────────────────────┘

VOLUMES:
  /app/credentials     # GCP service account JSON
  /app/uploads         # Temporary upload directory
  /app/static/temp_reports  # Temporary documents
```

---

## 🌐 NETWORK FLOW & CORS CONFIGURATION

```
┌─────────────────────────────────────────────────────────────┐
│                     CORS CONFIGURATION                       │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Flask Server:                                               │
│  ┌────────────────────────────────────────────────────┐    │
│  │ CORS(app,                                          │    │
│  │   origins=["*", "http://127.0.0.1:8000"],         │    │
│  │   headers=["*"],                                   │    │
│  │   supports_credentials=True,                       │    │
│  │   methods=["GET", "POST", "PUT", "DELETE"]         │    │
│  │ )                                                  │    │
│  └────────────────────────────────────────────────────┘    │
│                                                              │
│  GCS Bucket:                                                 │
│  ┌────────────────────────────────────────────────────┐    │
│  │ bucket.cors = [{                                   │    │
│  │   "origin": ["*"],                                 │    │
│  │   "responseHeader": [                              │    │
│  │     "Content-Type",                                │    │
│  │     "Access-Control-Allow-Origin",                 │    │
│  │     "x-goog-*"                                     │    │
│  │   ],                                               │    │
│  │   "method": ["GET", "POST", "PUT", "DELETE"],      │    │
│  │   "maxAgeSeconds": 7200                            │    │
│  │ }]                                                 │    │
│  └────────────────────────────────────────────────────┘    │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 📊 DATA FLOW BETWEEN COMPONENTS

```
USER INPUT              VIDEO DATA              AI ANALYSIS
    │                       │                         │
    ▼                       ▼                         ▼
┌────────┐           ┌──────────┐             ┌──────────┐
│ Title  │           │  Video   │             │  Gemini  │
│ + File │─────1─────│   File   │─────2───────│   API    │
└────────┘           └──────────┘             └──────────┘
                           │                         │
                           │                         │
                      3. FFmpeg                 4. Analysis
                      Splitting                  Results
                           │                         │
                           ▼                         ▼
                    ┌──────────────┐         ┌──────────────┐
                    │  Video Clips │         │ Text Content │
                    │  (GCS URLs)  │         │   (JSON)     │
                    └──────┬───────┘         └──────┬───────┘
                           │                        │
                           └────────────┬───────────┘
                                        │
                                  5. Merge & Refine
                                        │
                                        ▼
                                ┌───────────────┐
                                │ Combined Steps│
                                │    (dict)     │
                                └───────┬───────┘
                                        │
                      ┌─────────────────┼─────────────────┐
                      │                 │                 │
                 6. Grammar        7. Screenshots    8. Document
                 Correction         Extraction        Generation
                      │                 │                 │
                      ▼                 ▼                 ▼
              ┌──────────────┐   ┌──────────────┐  ┌──────────┐
              │ Corrected    │   │ Screenshot   │  │   Word   │
              │ Text         │───│ GCS Paths    │──│ Document │
              └──────────────┘   └──────────────┘  └──────────┘
                                                          │
                                                     9. Upload
                                                       to GCS
                                                          │
                                                          ▼
                                                   ┌─────────────┐
                                                   │ Signed URL  │
                                                   │ for Download│
                                                   └─────────────┘
```

---

## 🔧 CONFIGURATION & ENVIRONMENT MANAGEMENT

```
┌──────────────────────────────────────────────────────────────┐
│                   ENVIRONMENT VARIABLES                       │
├──────────────────────────────────────────────────────────────┤
│                                                               │
│  REQUIRED:                                                    │
│  ├─ GOOGLE_API_KEY             # Gemini API authentication   │
│  ├─ GCS_BUCKET_NAME            # Cloud storage bucket        │
│  └─ GOOGLE_APPLICATION_CREDENTIALS  # Path to JSON key       │
│                                                               │
│  OPTIONAL:                                                    │
│  ├─ PYTHON_ENV (production/development)                      │
│  ├─ CORS_ORIGIN (allowed frontend origins)                   │
│  ├─ PORT (default: 8000)                                     │
│  └─ DEBUG (True/False)                                       │
│                                                               │
│  LOADED VIA:                                                  │
│  └─ python-dotenv (.env file)                                │
│                                                               │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                      .env FILE STRUCTURE                      │
├──────────────────────────────────────────────────────────────┤
│                                                               │
│  GOOGLE_API_KEY=AIzaSyD...                                   │
│  GCS_BUCKET_NAME=video-sop-bucket                            │
│  PYTHON_ENV=production                                        │
│  CORS_ORIGIN=https://example.com                             │
│  PORT=8000                                                    │
│                                                               │
└──────────────────────────────────────────────────────────────┘
```

---

## 📦 DEPLOYMENT ARCHITECTURE

```
┌────────────────────────────────────────────────────────────┐
│                      PRODUCTION STACK                       │
├────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────────────────────────────────────────┐  │
│  │ GOOGLE CLOUD RUN                                    │  │
│  │ ────────────────────                                │  │
│  │ • Fully managed container platform                  │  │
│  │ • Auto-scaling (0 to N instances)                   │  │
│  │ • Pay-per-use pricing                               │  │
│  │ • HTTPS by default                                  │  │
│  │ • Custom domain support                             │  │
│  └──────────────────┬──────────────────────────────────┘  │
│                     │                                      │
│                     ▼                                      │
│  ┌─────────────────────────────────────────────────────┐  │
│  │ DOCKER CONTAINER                                    │  │
│  │ ────────────────────                                │  │
│  │ Image: gcr.io/project/video-sop:latest             │  │
│  │ Port: 8000                                          │  │
│  │ Memory: 2GB                                         │  │
│  │ CPU: 2 vCPU                                         │  │
│  │ Timeout: 900s (15 min)                              │  │
│  └──────────────────┬──────────────────────────────────┘  │
│                     │                                      │
│                     ▼                                      │
│  ┌─────────────────────────────────────────────────────┐  │
│  │ GOOGLE CLOUD STORAGE                                │  │
│  │ ────────────────────────                            │  │
│  │ Bucket: video-sop-bucket                           │  │
│  │ ├─ jobs/                                           │  │
│  │ │   ├─ {uuid}/input/      # Uploaded videos       │  │
│  │ │   ├─ {uuid}/clips/      # Split clips           │  │
│  │ │   ├─ {uuid}/screenshots/# Extracted frames       │  │
│  │ │   └─ {uuid}/output/     # Final documents       │  │
│  │ └─ Lifecycle: Auto-delete after 7 days             │  │
│  └──────────────────┬──────────────────────────────────┘  │
│                     │                                      │
│                     ▼                                      │
│  ┌─────────────────────────────────────────────────────┐  │
│  │ EXTERNAL APIS                                       │  │
│  │ ────────────────                                    │  │
│  │ • Google Gemini 2.0 Flash                          │  │
│  │ • LanguageTool API                                 │  │
│  └─────────────────────────────────────────────────────┘  │
│                                                             │
└────────────────────────────────────────────────────────────┘
```

---

**This architecture diagram provides a complete technical overview of the Video-to-SOP system, showing all components, data flows, and interactions.**

