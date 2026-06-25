export type ProfileSummary = {
  id: string;
  name: string;
  usable_glyphs: number;
  total_glyphs: number;
  rejected_glyphs: number;
  missing_count: number;
  contact_sheet_url: string;
};

export type GlyphStat = {
  label: string;
  usable: number;
  rejected: number;
  total: number;
  status: "ok" | "missing";
};

export type ProfileStats = {
  profile: string;
  total_glyphs: number;
  rejected_glyphs: number;
  usable_glyphs: number;
  missing: Array<{ kind: string; label: string; total: number }>;
  kinds: Record<string, GlyphStat[]>;
};

export type ReviewSheet = {
  kind: string;
  url: string;
  path: string;
};

export type ProfileDetail = {
  id: string;
  stats: ProfileStats;
  contact_sheet_url: string;
  rejects: { rejected_field_ids: string[]; notes?: string };
  review_sheets: ReviewSheet[];
};

export type ExportItem = {
  name: string;
  url: string;
  path: string;
};

export type Point = [number, number];

export type BaselineSegment = {
  x_start: number;
  y_start: number;
  x_end: number;
  y_end: number;
};

export type TemplateGeometry = {
  page_corners?: {
    top_left: Point;
    top_right: Point;
    bottom_right: Point;
    bottom_left: Point;
  };
  page_width?: number;
  page_height?: number;
  left_margin?: number;
  right_margin?: number;
  first_baseline_y?: number;
  last_baseline_y?: number;
  line_spacing?: number;
  line_count?: number;
  slope?: number;
  baselines?: BaselineSegment[];
};

export type NotebookTemplate = {
  id: string;
  name: string;
  image_path: string;
  geometry_path: string;
  image_url: string;
  geometry_exists: string;
};

const jsonHeaders = { "Content-Type": "application/json" };

export async function listProfiles(): Promise<ProfileSummary[]> {
  return request("/api/profiles");
}

export async function getProfile(profileId: string): Promise<ProfileDetail> {
  return request(`/api/profiles/${profileId}`);
}

export async function buildReview(profileId: string): Promise<Pick<ProfileDetail, "review_sheets" | "rejects">> {
  return request(`/api/profiles/${profileId}/review`, { method: "POST" });
}

export async function saveRejects(profileId: string, rejectedFieldIds: string[]): Promise<{ rejected_field_ids: string[] }> {
  return request(`/api/profiles/${profileId}/rejects`, {
    method: "PUT",
    headers: jsonHeaders,
    body: JSON.stringify({
      rejected_field_ids: rejectedFieldIds,
      notes: "Bad crops skipped by the renderer."
    })
  });
}

export async function generateTemplate(): Promise<{
  pdf_url: string;
  manifest_url: string;
  page_1_url: string;
  page_2_url: string;
}> {
  return request("/api/calibration/template", { method: "POST" });
}

export async function extractDefaultProfile(): Promise<unknown> {
  return request("/api/profiles/extract", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({
      profile_id: "default",
      scans: ["examples/filled-handwriting-page-1.jpg", "examples/filled-handwriting-page-2.jpg"],
      manifest: "examples/handwriting-template.manifest.json"
    })
  });
}

export async function renderHandwriting(payload: {
  profile_id: string;
  text: string;
  width: number;
  height: number;
  margin: number;
  line_spacing: number;
  seed: number;
}): Promise<{ output_url: string; output_path: string }> {
  return request("/api/render/handwriting", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export async function renderNotebook(payload: {
  profile_id: string;
  text: string;
  template_path?: string;
  geometry_path?: string;
  seed: number;
}): Promise<{ output_url: string; debug_url: string; output_path: string }> {
  return request("/api/render/notebook", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export async function listExports(): Promise<ExportItem[]> {
  return request("/api/exports");
}

export async function listTemplates(): Promise<NotebookTemplate[]> {
  return request("/api/templates");
}

export async function getTemplateGeometry(templateId: string): Promise<{ template: NotebookTemplate; geometry: TemplateGeometry }> {
  return request(`/api/templates/${templateId}/geometry`);
}

export async function saveTemplateGeometry(
  templateId: string,
  geometry: TemplateGeometry
): Promise<{ template: NotebookTemplate; geometry: TemplateGeometry }> {
  return request(`/api/templates/${templateId}/geometry`, {
    method: "PUT",
    headers: jsonHeaders,
    body: JSON.stringify({ geometry })
  });
}

export async function flattenTemplate(
  templateId: string,
  geometry: TemplateGeometry
): Promise<{ url: string; path: string; width: string; height: string }> {
  return request(`/api/templates/${templateId}/flatten`, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ geometry })
  });
}

export async function previewTemplate(
  templateId: string,
  payload: { geometry: TemplateGeometry; profile_id: string; text: string; seed: number }
): Promise<{ output_url: string; debug_url: string; output_path: string }> {
  return request(`/api/templates/${templateId}/preview`, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || response.statusText);
  }
  return response.json() as Promise<T>;
}
