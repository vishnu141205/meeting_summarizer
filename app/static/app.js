const form = document.getElementById("uploadForm");
const statusEl = document.getElementById("status");
const resultEl = document.getElementById("result");
const summaryText = document.getElementById("summaryText");
const transcriptText = document.getElementById("transcriptText");
const actionItemsEl = document.getElementById("actionItems");
const meetingsListEl = document.getElementById("meetingsList");

async function loadMeetings() {
  try {
    const response = await fetch("/api/meetings");
    if (!response.ok) {
      return;
    }

    const meetings = await response.json();
    meetingsListEl.innerHTML = "";

    if (!meetings.length) {
      meetingsListEl.innerHTML = "<li>No meetings processed yet.</li>";
      return;
    }

    meetings.forEach((meeting) => {
      const li = document.createElement("li");
      const createdAt = new Date(meeting.created_at).toLocaleString();
      li.textContent = `#${meeting.id} - ${meeting.original_filename} (${createdAt})`;
      meetingsListEl.appendChild(li);
    });
  } catch (_) {
    meetingsListEl.innerHTML = "<li>Could not load meeting history.</li>";
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const data = new FormData(form);
  statusEl.textContent = "Processing audio. This can take a few minutes...";
  resultEl.classList.add("hidden");

  try {
    const response = await fetch("/api/process", {
      method: "POST",
      body: data,
    });

    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "Processing failed");
    }

    summaryText.textContent = payload.summary;
    transcriptText.textContent = payload.transcript;

    actionItemsEl.innerHTML = "";
    payload.action_items.forEach((item) => {
      const li = document.createElement("li");
      li.textContent = `${item.task} | Owner: ${item.owner} | Due: ${item.due_date}`;
      actionItemsEl.appendChild(li);
    });

    resultEl.classList.remove("hidden");
    statusEl.textContent = "Done.";
    await loadMeetings();
  } catch (error) {
    statusEl.textContent = error.message;
  }
});

loadMeetings();
