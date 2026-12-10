


// Vite replaces this at build time. Set VITE_API_BASE_URL to the backend's
// Tailscale Serve URL for a deployed build, or use localhost for development.
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "/api")
  .replace(/\/+$/, "");

export async function uploadInvoice(file, mode = "hybrid_llm", topK = 6) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("mode", mode);
  formData.append("top_k", String(topK));

  const res = await fetch(`${API_BASE_URL}/upload-invoice`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Upload failed (${res.status})`);
  }
  return res.json();
}

export async function matchSinglePart(query, mode = "hybrid_llm", topK = 6) {
  const res = await fetch(`${API_BASE_URL}/match`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, mode, top_k: topK }),
  });

  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Match failed (${res.status})`);
  }
  return res.json();
}

export async function compareFourApproaches(query, topK = 6) {
  const params = new URLSearchParams({ query, top_k: String(topK) });
  const res = await fetch(`${API_BASE_URL}/compare?${params.toString()}`, {
    method: "POST",
  });

  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Compare failed (${res.status})`);
  }
  return res.json();
}

export async function confirmPartMapping(payload) {
  const res = await fetch(`${API_BASE_URL}/review/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Confirmation failed (${res.status})`);
  }
  return res.json();
}









// const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

// export async function uploadInvoice(file, mode = "hybrid_llm", topK = 6) {
//   const formData = new FormData();
//   formData.append("file", file);
//   formData.append("mode", mode);
//   formData.append("top_k", String(topK));

//   const res = await fetch(`${API_BASE_URL}/upload-invoice`, {
//     method: "POST",
//     body: formData,
//   });

//   if (!res.ok) {
//     const errText = await res.text();
//     throw new Error(errText || `Upload failed (${res.status})`);
//   }
//   return res.json();
// }

// export async function matchSinglePart(query, mode = "hybrid_llm", topK = 6) {
//   const res = await fetch(`${API_BASE_URL}/match`, {
//     method: "POST",
//     headers: { "Content-Type": "application/json" },
//     body: JSON.stringify({ query, mode, top_k: topK }),
//   });

//   if (!res.ok) {
//     const errText = await res.text();
//     throw new Error(errText || `Match failed (${res.status})`);
//   }
//   return res.json();
// }

// export async function compareFourApproaches(query, topK = 6) {
//   const params = new URLSearchParams({ query, top_k: String(topK) });
//   const res = await fetch(`${API_BASE_URL}/compare?${params.toString()}`, {
//     method: "POST",
//   });

//   if (!res.ok) {
//     const errText = await res.text();
//     throw new Error(errText || `Compare failed (${res.status})`);
//   }
//   return res.json();
// }

// export async function confirmPartMapping(payload) {
//   const res = await fetch(`${API_BASE_URL}/review/confirm`, {
//     method: "POST",
//     headers: { "Content-Type": "application/json" },
//     body: JSON.stringify(payload),
//   });

//   if (!res.ok) {
//     const errText = await res.text();
//     throw new Error(errText || `Confirmation failed (${res.status})`);
//   }
//   return res.json();
// }
