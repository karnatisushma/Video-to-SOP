/****************************************************
     * Utility function to prevent default behaviors
     ****************************************************/
function preventDefaults(e) {
    e.preventDefault();
    e.stopPropagation();
}

/****************************************************
 * Define the missing updateDropZoneText function
 ****************************************************/
function updateDropZoneText(message) {
    const dropZoneTextEl = document.getElementById('dropZoneText');
    if (dropZoneTextEl) {
        dropZoneTextEl.textContent = message;
    }
}

/****************************************************
 * Drag & Drop Setup - attach events via JavaScript
 ****************************************************/
document.addEventListener('DOMContentLoaded', function() {
    // Get references to DOM elements
    const dropZone = document.getElementById('dropZone');
    const videoFileInput = document.getElementById('videoFile');
    const dropZoneTextEl = document.getElementById('dropZoneText');
    
    // Check if elements exist before adding event listeners
    if (dropZone && videoFileInput && dropZoneTextEl) {
        // Attach drag event listeners to the dropZone element
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
            dropZone.addEventListener(eventName, preventDefaults, false);
        });

        // Change styling on drag events
        dropZone.addEventListener('dragenter', () => {
            dropZone.classList.remove('border-gray-300');
            dropZone.classList.add('border-primary', 'bg-primary', 'bg-opacity-10');
        });
        dropZone.addEventListener('dragover', () => {
            dropZone.classList.add('border-primary', 'bg-primary', 'bg-opacity-10');
        });
        dropZone.addEventListener('dragleave', () => {
            dropZone.classList.remove('border-primary', 'bg-primary', 'bg-opacity-10');
            dropZone.classList.add('border-gray-300');
        });

        dropZone.addEventListener('drop', (e) => {
            // Remove drag-over styling
            dropZone.classList.remove('border-primary', 'bg-primary', 'bg-opacity-10');
            dropZone.classList.add('border-gray-300');

            const dt = e.dataTransfer;
            const files = dt.files;
            if (files.length > 0) {
                const file = files[0];
                if (file.type.startsWith('video/')) {
                    // Use DataTransfer to create a new FileList
                    const dataTransfer = new DataTransfer();
                    dataTransfer.items.add(file);
                    videoFileInput.files = dataTransfer.files;

                    // Update the drop zone text to show the filename and size
                    const fileName = file.name;
                    const fileSize = (file.size / (1024 * 1024)).toFixed(2);
                    updateDropZoneText(`Selected: ${fileName} (${fileSize} MB)`);
                } else {
                    alert('Please upload a video file');
                }
            }
        });

        // Update when file input changes (e.g. when clicked)
        videoFileInput.addEventListener('change', function() {
            if (this.files && this.files[0]) {
                const file = this.files[0];
                const fileName = file.name;
                const fileSize = (file.size / (1024 * 1024)).toFixed(2);
                updateDropZoneText(`Selected: ${fileName} (${fileSize} MB)`);
            }
        });
    } else {
        console.error('Required DOM elements not found:', {
            dropZone: !!dropZone,
            videoFileInput: !!videoFileInput,
            dropZoneTextEl: !!dropZoneTextEl
        });
    }

    // Also wrap the form submission in the same DOMContentLoaded event
    const uploadForm = document.getElementById('uploadForm');
    const fileInput = document.getElementById('videoFile');
    const titleInput = document.getElementById('videoTitle');
    
    console.log('Initial DOM elements:', {
        uploadForm: !!uploadForm,
        fileInput: !!fileInput,
        titleInput: !!titleInput
    });
    
    if (uploadForm && fileInput && titleInput) {
        uploadForm.addEventListener('submit', async function(e) {
            e.preventDefault();
            
            console.log('Form submitted');
            console.log('File input at submission:', fileInput);
            console.log('File input files:', fileInput.files);
            
            const file = fileInput.files[0];
            const title = titleInput.value.trim();
            
            console.log('Selected file:', file);
            console.log('Title:', title);
            
            // Validate inputs
            if (!file) {
                alert('Please select a video file first');
                return;
            }
            
            // Generate request ID for tracking
            requestId = 'req_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
            
            // Clone the file to ensure it doesn't get garbage collected
            const fileClone = new File([file], file.name, { type: file.type });
            
            try {
                // Show progress section
                document.getElementById('progressSection').classList.remove('hidden');
                document.getElementById('logs-container').innerHTML = '<div class="log-entry"><span class="log-timestamp">[00:00:00]</span><span class="log-level-info">INFO:</span><span class="log-message">Starting upload process...</span></div>';

                // Reset progress indicators
                resetProgressSteps();
                updateProgressStep('upload');
                processingStartTime = Date.now();

                // 1. Get upload URL from server
                addLogEntry('Requesting upload URL...', 'info');
                console.log('Getting upload URL for file:', file.name);
                const urlData = await getResumableUrl(file.name);
                console.log('Received URL data:', urlData);

                if (!urlData.upload_url || !urlData.blob_path) {
                    throw new Error('Invalid upload URL response');
                }

                // 2. Upload file directly to GCS with progress tracking
                addLogEntry('Starting direct upload to storage...', 'info');
                try {
                    await uploadFileToGCSWithProgress(file, urlData.upload_url);
                    addLogEntry('Upload completed successfully', 'info');
                } catch (uploadError) {
                    console.error('Upload error:', uploadError);
                    throw new Error(`Upload failed: ${uploadError.message}`);
                }

                // 3. Start processing on server
                addLogEntry('Starting video processing...', 'info');
                const processData = new FormData();
                processData.append('blob_path', urlData.blob_path);
                processData.append('title', title);
                processData.append('request_id', requestId);

                // Start log polling
                startLogPolling();

                const response = await fetch('/process_video', {
                    method: 'POST',
                    body: processData,
                    headers: {
                        'X-Requested-With': 'XMLHttpRequest',
                        'X-Request-ID': requestId
                    }
                });

                const result = await response.json();

                if (result.success) {
                    // Stop polling logs
                    stopLogPolling();

                    // Update UI to show completion
                    updateProgressStep('completed');
                    addLogEntry('Processing completed successfully!', 'info');

                    // Show results section
                    document.getElementById('resultsSection').classList.remove('hidden');

                    // Update download button
                    const downloadBtn = document.getElementById('downloadBtn');
                    downloadBtn.dataset.reportPath = result.report_blob_path;
                    downloadBtn.dataset.title = title;
                    downloadBtn.onclick = () => {
                        const reportPath = downloadBtn.dataset.reportPath;
                        if (reportPath) {
                            window.location.href = `/download_report/${encodeURIComponent(reportPath)}`;
                        } else {
                            console.error('Report path not found');
                            alert('Report path not found');
                        }
                    };

                    // Refresh project list
                    publicProjects = await fetchProjects();
                    renderProjects();
                } else {
                    throw new Error(result.error || 'Processing failed');
                }
            } catch (error) {
                stopLogPolling();
                console.error('Error:', error);
                addLogEntry(`Error: ${error.message || 'Unknown error occurred'}`, 'error');
                alert('An error occurred: ' + error.message);
            }
        });
    } else {
        console.error('Required form elements not found:', {
            uploadForm: !!uploadForm,
            fileInput: !!fileInput,
            titleInput: !!titleInput
        });
    }
});

/****************************************************
 * GLOBALS
 ****************************************************/
let publicProjects = [];
let currentProjectId = null;
let processingStartTime = null;
let logPollingInterval = null;
let currentProcessingStep = 'upload';
let requestId = null;

/****************************************************
 * 1) Fetch Projects on page load
 ****************************************************/
document.addEventListener('DOMContentLoaded', async () => {
    publicProjects = await fetchProjects();
    renderProjects();
});

async function fetchProjects() {
    try {
        let username = "{{ session.get('username', '') }}";  // Assuming username is stored in session
        let password = "{{ session.get('password', '') }}";  // You might need to adjust this based on your auth setup
        const response = await fetch('/user/projects', {
            method: 'POST',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
            body: new URLSearchParams({ username: username, password: password })
        });
        if (!response.ok) {
            throw new Error('Failed to load projects');
        }
        return await response.json();
    } catch (error) {
        console.error(error);
        return [];
    }
}

/****************************************************
 * 2) Render Projects w/ Serial Number & Correct Download Path
 ****************************************************/
function renderProjects() {
    const container = document.getElementById('projectsContainer');
    if (!container) {
        console.error("Projects container not found");
        return;
    }
    container.innerHTML = '';

    if (!publicProjects.length) {
        return;
    }

    publicProjects.forEach((proj, idx) => {
        const rowNumber = idx + 1;

        const card = document.createElement('div');
        card.className = 'bg-white rounded-xl shadow-lg p-6 hover:shadow-xl transition-all transform hover:-translate-y-1';

        // Title with Serial Number
        const titleEl = document.createElement('h2');
        titleEl.className = 'text-xl font-bold text-gray-800 mb-3';
        titleEl.textContent = `${rowNumber} - ${proj.title || '(No Title)'}`;
        card.appendChild(titleEl);

        // Status with badge
        const statusEl = document.createElement('div');
        statusEl.className = 'inline-flex items-center px-2.5 py-0.5 rounded-full text-sm font-medium bg-primary text-white mb-3';
        statusEl.textContent = proj.status || 'N/A';
        card.appendChild(statusEl);

        // Created At with modern formatting
        if (proj.created_at) {
            const dt = new Date(proj.created_at).toLocaleString('en-IN', {
                day: '2-digit',
                month: '2-digit',
                year: 'numeric',
                hour: '2-digit',
                minute: '2-digit',
                hour12: false
            });
            const createdOnEl = document.createElement('p');
            createdOnEl.className = 'text-sm text-gray-600 mt-2';
            createdOnEl.innerHTML = `<span class="font-medium">Created:</span> ${dt}`;
            card.appendChild(createdOnEl);
        }

        // Report Link
        if (proj.report_path) {
            const link = document.createElement('a');
            link.href = `/download_report/${proj.report_path}`;
            link.target = '_blank';
            link.className = 'inline-flex items-center mt-4 px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-primary hover:bg-primary-hover focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary transition-all';
            link.innerHTML = `
          <svg class="mr-2 h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/>
          </svg>
          Download Report
        `;
            card.appendChild(link);
        }

        container.appendChild(card);
    });
}

/****************************************************
 * 3) Update Progress Modal (unchanged functionality)
 ****************************************************/
const updateProgressOverlay = document.getElementById('updateProgressOverlay');
const transcriptionTextEl = document.getElementById('transcriptionText');
const startPauseBtn = document.getElementById('startPauseBtn');
const stopBtn = document.getElementById('stopBtn');
const labelText = document.getElementById('labelText');
const circleEl = document.getElementById('recordingCircle');
const shadowCircles = circleEl.querySelectorAll('.shadow-circle');

let mediaRecorder;
let audioContext;
let analyser;
let dataArray;
let animationId;
let audioChunks = [];

function openUpdateProgressModal(projectId) {
    currentProjectId = projectId;
    updateProgressOverlay.style.display = 'flex';
    resetRecordingUI();
}
function closeUpdateProgressModal() {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
    }
    updateProgressOverlay.style.display = 'none';
}

function resetRecordingUI() {
    transcriptionTextEl.value = '';
    labelText.textContent = 'Ready to record';
    stopBtn.disabled = true;
    startPauseBtn.innerHTML = `
      <svg viewBox="0 0 24 24">
        <path d="M5 3v18l15-9z"></path>
      </svg>`;
    circleEl.style.transform = 'scale(1)';
    circleEl.style.boxShadow = '0 0 15px rgba(255, 255, 255, 0.1)';
    shadowCircles.forEach((shadow) => {
        shadow.style.transform = 'translate(-50%, -50%) scale(1)';
        shadow.style.boxShadow = 'none';
    });
    cancelAnimationFrame(animationId);
}

startPauseBtn.addEventListener('click', () => {
    if (!mediaRecorder || mediaRecorder.state === 'inactive') {
        startRecording();
        startPauseBtn.innerHTML = `
        <svg viewBox="0 0 24 24">
          <rect x="6" y="4" width="4" height="16"></rect>
          <rect x="14" y="4" width="4" height="16"></rect>
        </svg>`;
    } else if (mediaRecorder.state === 'recording') {
        mediaRecorder.pause();
        labelText.textContent = 'Paused...';
        startPauseBtn.innerHTML = `
        <svg viewBox="0 0 24 24">
          <path d="M5 3v18l15-9z"></path>
        </svg>`;
    } else if (mediaRecorder.state === 'paused') {
        mediaRecorder.resume();
        labelText.textContent = 'Recording...';
        startPauseBtn.innerHTML = `
        <svg viewBox="0 0 24 24">
          <rect x="6" y="4" width="4" height="16"></rect>
          <rect x="14" y="4" width="4" height="16"></rect>
        </svg>`;
    }
});

stopBtn.addEventListener('click', () => {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
    }
});

async function startRecording() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        audioContext = new AudioContext();
        analyser = audioContext.createAnalyser();
        analyser.fftSize = 1024;
        dataArray = new Uint8Array(analyser.fftSize);

        const source = audioContext.createMediaStreamSource(stream);
        source.connect(analyser);

        mediaRecorder = new MediaRecorder(stream);
        audioChunks = [];

        mediaRecorder.ondataavailable = (event) => {
            if (event.data.size > 0) {
                audioChunks.push(event.data);
            }
        };

        mediaRecorder.onstart = () => {
            labelText.textContent = 'Recording...';
            stopBtn.disabled = false;
        };

        mediaRecorder.onstop = async () => {
            labelText.textContent = 'Recording stopped';
            cancelAnimationFrame(animationId);

            stream.getTracks().forEach(track => track.stop());

            const audioBlob = new Blob(audioChunks, { type: "audio/webm" });
            try {
                const formData = new FormData();
                formData.append("file", audioBlob, "recording.webm");
                const response = await fetch("/transcribe_draft", {
                    method: "POST",
                    body: formData,
                });
                const data = await response.json();

                if (data.transcription) {
                    transcriptionTextEl.value = data.transcription;
                } else {
                    alert("No transcription returned.");
                }
            } catch (err) {
                console.error("Error uploading to /transcribe_draft:", err);
            }

            stopBtn.disabled = true;
            startPauseBtn.innerHTML = `
          <svg viewBox="0 0 24 24">
            <path d="M5 3v18l15-9z"></path>
          </svg>`;
        };

        mediaRecorder.start();
        animateCircle();
    } catch (err) {
        console.error("Error accessing mic:", err);
        alert("Mic error: " + err);
    }
}

function animateCircle() {
    animationId = requestAnimationFrame(animateCircle);
    analyser.getByteTimeDomainData(dataArray);

    let sum = 0;
    for (let i = 0; i < dataArray.length; i++) {
        const val = (dataArray[i] - 128) / 128;
        sum += Math.abs(val);
    }
    const amplitude = sum / dataArray.length;

    const minScale = 0.85;
    const maxScale = 1.6;
    const scale = minScale + (maxScale - minScale) * amplitude;
    circleEl.style.transform = `scale(${scale})`;

    const glowSize = amplitude * 50 + 10;
    circleEl.style.boxShadow = `0 0 ${glowSize}px rgba(255,255,255,0.3)`;

    shadowCircles.forEach((shadow, index) => {
        const offset = 0.2 * (index + 1);
        shadow.style.transform = `translate(-50%, -50%) scale(${scale + offset})`;
        shadow.style.boxShadow = `0 0 ${glowSize + 10 * index}px rgba(255,255,255,0.2)`;
    });
}

document.getElementById('finalSubmitBtn').addEventListener('click', async () => {
    const text = transcriptionTextEl.value.trim();
    if (!text) {
        alert("Please provide some text before submitting.");
        return;
    }
    if (!currentProjectId) {
        alert("No project selected!");
        return;
    }
    try {
        const formData = new FormData();
        formData.append("final_text", text);
        formData.append("project_id", currentProjectId);

        const response = await fetch("/submit_report", {
            method: "POST",
            body: formData
        });
        const data = await response.json();
        if (response.ok) {
            alert("Report submitted successfully!");
            closeUpdateProgressModal();
        } else {
            alert("Error submitting report: " + (data.detail || "Unknown error"));
        }
    } catch (err) {
        console.error("Error in final submit:", err);
    }
});

/****************************************************
 * 4) View History Modal
 ****************************************************/
const viewHistoryOverlay = document.getElementById('viewHistoryOverlay');
const historyContainer = document.getElementById('historyContainer');

function openViewHistoryModal(projectId) {
    currentProjectId = projectId;
    viewHistoryOverlay.style.display = 'flex';
    loadProjectHistory(projectId);
}
function closeViewHistoryModal() {
    viewHistoryOverlay.style.display = 'none';
    historyContainer.innerHTML = '';
}

async function loadProjectHistory(projectId) {
    historyContainer.innerHTML = '<p>Loading...</p>';
    try {
        const res = await fetch(`/fetch_project_history?project_id=${projectId}`);
        if (!res.ok) {
            throw new Error("Failed to fetch project history");
        }
        const data = await res.json();
        renderProjectHistory(data);
    } catch (err) {
        console.error(err);
        historyContainer.innerHTML = '<p class="text-red-500">Error loading history.</p>';
    }
}

function renderProjectHistory(historyData) {
    if (!historyData || !historyData.length) {
        historyContainer.innerHTML = '<p>No history found for this project.</p>';
        return;
    }
    historyContainer.innerHTML = '';
    historyData.forEach(item => {
        const wrapper = document.createElement('div');
        wrapper.className = 'history-item';

        const utcDate = new Date(item.timestamp);
        const localTime = utcDate.toLocaleString('en-IN', {
            day: '2-digit',
            month: '2-digit',
            year: 'numeric',
            hour12: false,
            hour: '2-digit',
            minute: '2-digit'
        });

        const timeEl = document.createElement('div');
        timeEl.className = 'history-date';
        timeEl.textContent = `Submitted on: ${localTime}`;
        wrapper.appendChild(timeEl);

        const safeHtml = DOMPurify.sanitize(marked.parse(item.transcription_formatted || ''));
        const textEl = document.createElement('div');
        textEl.innerHTML = safeHtml;
        wrapper.appendChild(textEl);

        historyContainer.appendChild(wrapper);
    });
}

/****************************************************
 * 5) Log Polling and Progress Tracking
 ****************************************************/
function startLogPolling() {
    // Clear any existing interval
    if (logPollingInterval) {
        clearInterval(logPollingInterval);
    }

    // Poll for logs every 2 seconds
    logPollingInterval = setInterval(fetchProcessingLogs, 2000);
}

function stopLogPolling() {
    if (logPollingInterval) {
        clearInterval(logPollingInterval);
        logPollingInterval = null;
    }
}

async function fetchProcessingLogs() {
    if (!requestId) return;

    try {
        const response = await fetch(`/get_processing_logs?request_id=${requestId}`);
        if (!response.ok) {
            console.error('Failed to fetch logs');
            return;
        }

        const data = await response.json();

        // Update logs container
        updateLogsDisplay(data.logs);

        // Update progress based on current step
        if (data.current_step) {
            updateProgressStep(data.current_step);
        }

        // If processing is complete, stop polling
        if (data.status === 'completed' || data.status === 'error') {
            stopLogPolling();

            if (data.status === 'error') {
                addLogEntry(`Processing failed: ${data.error_message || 'Unknown error'}`, 'error');
            }
        }
    } catch (error) {
        console.error('Error fetching logs:', error);
    }
}

function updateLogsDisplay(logs) {
    if (!logs || !logs.length) return;

    const logsContainer = document.getElementById('logs-container');

    // Clear existing logs if this is a fresh batch
    if (logs[0].is_first_batch) {
        logsContainer.innerHTML = '';
    }

    // Add new log entries
    logs.forEach(log => {
        addLogEntry(log.message, log.level, log.timestamp);
    });

    // Scroll to bottom
    logsContainer.scrollTop = logsContainer.scrollHeight;
}

function addLogEntry(message, level = 'info', timestamp = null) {
    const logsContainer = document.getElementById('logs-container');

    // Calculate elapsed time if timestamp not provided
    if (!timestamp) {
        const elapsedMs = Date.now() - processingStartTime;
        const seconds = Math.floor((elapsedMs / 1000) % 60).toString().padStart(2, '0');
        const minutes = Math.floor((elapsedMs / (1000 * 60)) % 60).toString().padStart(2, '0');
        const hours = Math.floor(elapsedMs / (1000 * 60 * 60)).toString().padStart(2, '0');
        timestamp = `${hours}:${minutes}:${seconds}`;
    }

    const logEntry = document.createElement('div');
    logEntry.className = 'log-entry';

    const timestampSpan = document.createElement('span');
    timestampSpan.className = 'log-timestamp';
    timestampSpan.textContent = `[${timestamp}]`;

    const levelSpan = document.createElement('span');
    levelSpan.className = `log-level-${level}`;
    levelSpan.textContent = `${level.toUpperCase()}:`;

    const messageSpan = document.createElement('span');
    messageSpan.className = 'log-message';
    messageSpan.textContent = ` ${message}`;

    logEntry.appendChild(timestampSpan);
    logEntry.appendChild(levelSpan);
    logEntry.appendChild(messageSpan);

    logsContainer.appendChild(logEntry);
    logsContainer.scrollTop = logsContainer.scrollHeight;
}

/****************************************************
 * 6) Progress Steps Visualization
 ****************************************************/
function resetProgressSteps() {
    // Reset all steps to inactive
    document.querySelectorAll('.progress-step').forEach(step => {
        step.classList.remove('active', 'completed');
    });

    // Reset progress line
    document.getElementById('progressLineFill').style.width = '0%';

    // Reset current step text
    document.getElementById('currentStepText').textContent = 'Preparing...';
    document.getElementById('progressText').textContent = '0%';
    document.getElementById('progressBar').style.width = '0%';
}

function updateProgressStep(step) {
    // Map of steps to their index and display text
    const steps = {
        'upload': { index: 1, text: 'Uploading video...' },
        'initializing': { index: 1, text: 'Initializing...' },
        'split': { index: 2, text: 'Splitting video into clips...' },
        'analyze': { index: 3, text: 'Analyzing full video...' },
        'process': { index: 4, text: 'Processing clips...' },
        'combine': { index: 5, text: 'Combining analysis...' },
        'screenshots': { index: 6, text: 'Capturing screenshots...' },
        'report': { index: 7, text: 'Generating report...' },
        'completed': { index: 7, text: 'Processing complete!' }
    };

    if (!steps[step]) return;

    currentProcessingStep = step;
    const stepInfo = steps[step];

    // Update step text
    document.getElementById('currentStepText').textContent = stepInfo.text;

    // Calculate progress percentage
    const progressPercent = Math.round((stepInfo.index / 7) * 100);
    document.getElementById('progressText').textContent = `${progressPercent}%`;
    document.getElementById('progressBar').style.width = `${progressPercent}%`;

    // Update progress line fill
    document.getElementById('progressLineFill').style.width = `${progressPercent}%`;

    // Update step indicators
    document.querySelectorAll('.progress-step').forEach(stepEl => {
        const stepIndex = parseInt(stepEl.textContent.trim());

        if (stepIndex < stepInfo.index) {
            // Previous steps are completed
            stepEl.classList.remove('active');
            stepEl.classList.add('completed');
        } else if (stepIndex === stepInfo.index) {
            // Current step is active
            stepEl.classList.add('active');
            stepEl.classList.remove('completed');
        } else {
            // Future steps are inactive
            stepEl.classList.remove('active', 'completed');
        }
    });
}

// Function to parse log messages and update progress step
function detectStepFromLogMessage(message) {
    if (message.includes('Starting VideoFileClip initialization')) {
        return 'initializing';
    } else if (message.includes('Starting split_video function')) {
        return 'split';
    } else if (message.includes('Analyzed the full video')) {
        return 'analyze';
    } else if (message.includes('Processed each clip for step-by-step response')) {
        return 'process';
    } else if (message.includes('Combined full video and step-by-step summaries')) {
        return 'combine';
    } else if (message.includes('Captured screenshots from clips')) {
        return 'screenshots';
    } else if (message.includes('Generated the PDF/Word document')) {
        return 'report';
    } else if (message.includes('Video processed successfully')) {
        return 'completed';
    }
    return null;
}

async function getResumableUrl(filename) {
    const formData = new FormData();
    formData.append('filename', filename);

    const res = await fetch('/get_upload_url', {
        method: 'POST',
        body: formData
    });

    if (!res.ok) {
        throw new Error('Failed to get upload URL');
    }

    return await res.json(); // { upload_url, blob_path }
}

async function uploadFileToGCS(file, uploadUrl) {
    const uploadRes = await fetch(uploadUrl, {
        method: 'PUT',
        headers: {
            'Content-Type': file.type,
        },
        body: file
    });

    if (!uploadRes.ok) {
        throw new Error('Upload to storage failed: ' + (await uploadRes.text()));
    }

    return uploadRes;
}

// Optional: Add upload progress tracking
async function uploadFileToGCSWithProgress(file, uploadUrl) {
    return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        
        xhr.upload.addEventListener('progress', (event) => {
            if (event.lengthComputable) {
                const percentComplete = (event.loaded / event.total) * 100;
                document.getElementById('progressBar').style.width = percentComplete + '%';
                document.getElementById('progressText').textContent = Math.round(percentComplete) + '%';
                addLogEntry(`Upload progress: ${Math.round(percentComplete)}%`, 'info');
            }
        });

        xhr.addEventListener('load', () => {
            if (xhr.status >= 200 && xhr.status < 300) {
                resolve(xhr.response);
            } else {
                reject(new Error(`Upload failed: ${xhr.statusText}`));
            }
        });

        xhr.addEventListener('error', () => reject(new Error('Network error during upload')));
        xhr.addEventListener('abort', () => reject(new Error('Upload aborted')));

        xhr.open('PUT', uploadUrl, true);  // Changed from POST to PUT
        xhr.setRequestHeader('Content-Type', file.type);
        xhr.send(file);
    });
}

function handleFileSelect(event) {
    const file = event.target.files[0];
    if (file) {
        console.log('File selected:', file);
        const dropZoneText = document.getElementById('dropZoneText');
        const fileSize = (file.size / (1024 * 1024)).toFixed(2);
        dropZoneText.innerHTML = `Selected: ${file.name} (${fileSize} MB)`;
    }
}