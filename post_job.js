(function () {
    "use strict";
    var form = document.getElementById("postJobForm");
    if (!form) return;

    var description = document.getElementById("jobDescription");
    var count = document.getElementById("descriptionCount");
    var imageInput = document.getElementById("jobImage");
    var imagePreview = document.getElementById("jobImagePreview");
    var imageEmpty = document.getElementById("imageEmpty");
    var removeImage = document.getElementById("removeJobImage");
    var recordButton = document.getElementById("recordVoice");
    var recordTitle = document.getElementById("recordTitle");
    var recordStatus = document.getElementById("recordStatus");
    var timer = document.getElementById("recordTimer");
    var voicePreview = document.getElementById("voicePreview");
    var voiceUpload = document.getElementById("voiceUpload");
    var recorder = null;
    var chunks = [];
    var startedAt = 0;
    var tickHandle = null;
    var voiceUrl = null;

    function updateCount() { count.textContent = description.value.length + "/200"; }
    description.addEventListener("input", updateCount);
    updateCount();

    imageInput.addEventListener("change", function () {
        var file = imageInput.files && imageInput.files[0];
        if (!file) return;
        if (!/^image\/(png|jpeg|webp)$/.test(file.type)) {
            alert("Please choose a JPG, PNG or WebP image."); imageInput.value = ""; return;
        }
        if (file.size > 5 * 1024 * 1024) {
            alert("Image size must be 5 MB or less."); imageInput.value = ""; return;
        }
        var reader = new FileReader();
        reader.onload = function (event) {
            imagePreview.src = event.target.result;
            imagePreview.hidden = false;
            imageEmpty.hidden = true;
            removeImage.hidden = false;
        };
        reader.readAsDataURL(file);
    });

    removeImage.addEventListener("click", function () {
        imageInput.value = ""; imagePreview.removeAttribute("src");
        imagePreview.hidden = true; imageEmpty.hidden = false; removeImage.hidden = true;
    });

    function updateTimer() {
        var seconds = Math.floor((Date.now() - startedAt) / 1000);
        timer.textContent = String(Math.floor(seconds / 60)).padStart(2, "0") + ":" + String(seconds % 60).padStart(2, "0");
    }

    async function startRecording() {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
            recordStatus.textContent = "Voice recording is not supported in this browser.";
            return;
        }
        try {
            var stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            chunks = [];
            recorder = new MediaRecorder(stream);
            recorder.addEventListener("dataavailable", function (event) { if (event.data && event.data.size) chunks.push(event.data); });
            recorder.addEventListener("stop", function () {
                var blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
                if (voiceUrl) URL.revokeObjectURL(voiceUrl);
                voiceUrl = URL.createObjectURL(blob);
                voicePreview.src = voiceUrl;
                voicePreview.hidden = false;
                var voiceFile = new File([blob], "job-voice." + ((recorder.mimeType || "audio/webm").includes("ogg") ? "ogg" : "webm"), {type: blob.type});
                var transfer = new DataTransfer(); transfer.items.add(voiceFile); voiceUpload.files = transfer.files;
                stream.getTracks().forEach(function (track) { track.stop(); });
                recordTitle.textContent = "Voice preview ready";
                recordStatus.textContent = "This recording stays in the current page only.";
            });
            recorder.start();
            startedAt = Date.now();
            updateTimer();
            tickHandle = window.setInterval(updateTimer, 1000);
            recordButton.textContent = "■";
            recordButton.classList.add("recording");
            recordStatus.textContent = "Recording... tap the button to stop";
        } catch (error) {
            recordStatus.textContent = "Microphone permission was not granted.";
        }
    }

    function stopRecording() {
        if (recorder && recorder.state !== "inactive") recorder.stop();
        if (tickHandle) window.clearInterval(tickHandle);
        tickHandle = null;
        recordButton.textContent = "🎙";
        recordButton.classList.remove("recording");
    }

    recordButton.addEventListener("click", function () {
        if (recorder && recorder.state === "recording") stopRecording();
        else startRecording();
    });

    form.addEventListener("submit", function (event) {
        var dateInput = document.getElementById("workDate");
        if (dateInput.value) {
            var chosen = new Date(dateInput.value + "T00:00:00");
            var today = new Date(); today.setHours(0, 0, 0, 0);
            if (chosen < today) {
                event.preventDefault();
                alert("Work start date cannot be in the past.");
                dateInput.focus();
                return;
            }
        }
        if (recorder && recorder.state === "recording") {
            event.preventDefault();
            stopRecording();
            recordStatus.textContent = "Recording stopped. Wait for the preview, then submit the job again.";
            return;
        }
        // Image and recorded voice are submitted to Flask with the job form.
    });
})();
