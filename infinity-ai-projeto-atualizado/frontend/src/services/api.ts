import type { Project, ScoreData, Suggestion, SuggestionStatus, ValidationRun, Version, VersionDetail } from "../types";

const BASE = "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, init);
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const body = await res.json();
      msg = typeof body.detail === "string" ? body.detail : msg;
    } catch {
      /* corpo sem JSON */
    }
    throw new Error(msg);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

const post = (path: string, body?: unknown) =>
  request<never>(path, {
    method: "POST",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });

export const api = {
  health: () => request<{ ai_provider: string; version: string }>("/health"),
  listProjects: () => request<Project[]>("/projects"),
  getProject: (id: number) => request<Project>(`/projects/${id}`),
  createProject: (name: string, description: string) =>
    post("/projects", { name, description }) as Promise<Project>,
  deleteProject: (id: number) => request<void>(`/projects/${id}`, { method: "DELETE" }),
  listVersions: (projectId: number) => request<Version[]>(`/projects/${projectId}/versions`),
  uploadVersion: (projectId: number, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Version>(`/projects/${projectId}/versions`, { method: "POST", body: form });
  },
  getVersion: (id: number) => request<VersionDetail>(`/versions/${id}`),
  getScore: (versionId: number) => request<ScoreData>(`/versions/${versionId}/score`),
  validate: (versionId: number) => post(`/versions/${versionId}/validate`) as Promise<ValidationRun>,
  validationHistory: (versionId: number) => request<ValidationRun[]>(`/versions/${versionId}/validations`),
  exportProject: async (versionId: number) => {
    const res = await fetch(`${BASE}/versions/${versionId}/export`);
    if (!res.ok) {
      let msg = res.statusText;
      try { const body = await res.json(); msg = typeof body.detail === "string" ? body.detail : msg; } catch { /* sem corpo JSON */ }
      throw new Error(msg);
    }
    return res.blob();
  },
  listSuggestions: (versionId: number) => request<Suggestion[]>(`/versions/${versionId}/suggestions`),
  decide: (id: number, action: "approve" | "reject" | "reset") =>
    post(`/suggestions/${id}/${action}`) as Promise<Suggestion>,
};

export type { SuggestionStatus };
