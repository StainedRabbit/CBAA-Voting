async function refreshResults() {
  if (!window.resultsUrl) return;

  const response = await fetch(window.resultsUrl);
  const data = await response.json();
  const body = document.getElementById("results-body");
  if (!body) return;

  if (!data.positions.length) {
    body.innerHTML = '<section class="panel"><p class="muted">No positions or candidates yet.</p></section>';
    return;
  }

  body.innerHTML = data.positions.map(positionTemplate).join("");
}

function positionTemplate(group) {
  const rows = group.candidates.length
    ? group.candidates.map(candidateTemplate).join("")
    : '<tr><td colspan="4">No candidates yet.</td></tr>';

  return `
    <article class="panel result-position">
      <div class="panel-heading">
        <h2>${escapeHtml(group.position)}</h2>
        <span class="muted">Ranked by votes</span>
      </div>
      <table class="results-table">
        <thead>
          <tr>
            <th>Rank</th>
            <th>Candidate</th>
              <th>Student Number</th>
            <th>Votes</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </article>
  `;
}

function candidateTemplate(candidate) {
  return `
    <tr>
      <td>#${escapeHtml(String(candidate.rank))}</td>
      <td>${escapeHtml(candidate.candidate)}</td>
      <td>${escapeHtml(candidate.student_id)}</td>
      <td>${escapeHtml(String(candidate.votes))}</td>
    </tr>
  `;
}

function escapeHtml(value) {
  const element = document.createElement("span");
  element.textContent = value;
  return element.innerHTML;
}

setInterval(refreshResults, 5000);
