import {
  Archive,
  BarChart3,
  BookOpen,
  CheckCircle2,
  ClipboardPen,
  Copy,
  Download,
  Eraser,
  FileText,
  FolderOpen,
  Grid3X3,
  Highlighter,
  Image as ImageIcon,
  NotebookPen,
  PenLine,
  RefreshCcw,
  Scissors,
  Settings2,
  Sparkles,
  Upload,
  Wand2,
  XCircle
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  buildReview,
  extractDefaultProfile,
  flattenTemplate,
  generateTemplate,
  getTemplateGeometry,
  getProfile,
  listTemplates,
  listExports,
  previewTemplate,
  listProfiles,
  renderHandwriting,
  renderNotebook,
  saveTemplateGeometry,
  saveRejects,
  type BaselineSegment,
  type ExportItem,
  type NotebookTemplate,
  type Point,
  type ProfileDetail,
  type ProfileSummary,
  type ReviewSheet,
  type TemplateGeometry
} from "./api";

type PageId = "dashboard" | "profiles" | "calibration" | "review" | "composer" | "templates" | "exports";

const navItems: Array<{ id: PageId; label: string; icon: LucideIcon }> = [
  { id: "dashboard", label: "Desk", icon: NotebookPen },
  { id: "profiles", label: "Profiles", icon: FolderOpen },
  { id: "calibration", label: "Calibration", icon: ClipboardPen },
  { id: "review", label: "Glyph Review", icon: Scissors },
  { id: "composer", label: "Composer", icon: PenLine },
  { id: "templates", label: "Templates", icon: BookOpen },
  { id: "exports", label: "Exports", icon: Archive }
];

const sampleText =
  "Hello there, this is a sample. Newton's law explains motion, force, and change.";

export function App() {
  const [page, setPage] = useState<PageId>(() => routeFromHash());
  const [profiles, setProfiles] = useState<ProfileSummary[]>([]);
  const [activeProfileId, setActiveProfileId] = useState("default");
  const [profile, setProfile] = useState<ProfileDetail | null>(null);
  const [exports, setExports] = useState<ExportItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function refreshAll(profileId = activeProfileId) {
    setError("");
    try {
      const [profileList, profileDetail, exportList] = await Promise.all([
        listProfiles(),
        getProfile(profileId),
        listExports()
      ]);
      setProfiles(profileList);
      setProfile(profileDetail);
      setExports(exportList);
      if (profileList[0] && !profileList.find((item) => item.id === profileId)) {
        setActiveProfileId(profileList[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load app data.");
    }
  }

  useEffect(() => {
    refreshAll();
  }, []);

  useEffect(() => {
    function onHashChange() {
      setPage(routeFromHash());
    }
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  async function runAction(action: () => Promise<unknown>) {
    setLoading(true);
    setError("");
    try {
      await action();
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setLoading(false);
    }
  }

  const activeProfile = profiles.find((item) => item.id === activeProfileId) ?? profiles[0];

  return (
    <div className="app-shell">
      <DoodleBackdrop />
      <aside className="sidebar" aria-label="Main navigation">
        <div className="brand-lockup">
          <div className="brand-mark"><PenLine size={26} /></div>
          <div>
            <p className="brand-kicker">Handwriting</p>
            <h1>Desk Buddy</h1>
          </div>
        </div>

        <nav className="notebook-tabs">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <a
                key={item.id}
                className={page === item.id ? "active" : ""}
                href={`#${item.id}`}
                onClick={() => setPage(item.id)}
              >
                <Icon size={18} />
                <span>{item.label}</span>
              </a>
            );
          })}
        </nav>

        <div className="sidebar-note">
          <Highlighter size={18} />
          <span>Review crops first. Rendering only gets as good as the profile.</span>
        </div>
      </aside>

      <main className="workspace">
        <header className="topbar">
          <div>
            <p className="eyebrow">local workspace</p>
            <h2>{pageTitle(page)}</h2>
          </div>
          <div className="topbar-actions">
            <select
              value={activeProfileId}
              onChange={(event) => {
                const next = event.target.value;
                setActiveProfileId(next);
                refreshAll(next);
              }}
            >
              {profiles.map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              ))}
            </select>
            <button className="icon-button" onClick={() => refreshAll()} title="Refresh app data">
              <RefreshCcw size={18} />
            </button>
          </div>
        </header>

        {error && <div className="error-banner"><XCircle size={18} />{error}</div>}
        {loading && <div className="working-strip"><span /> working with the paper stack...</div>}

        {page === "dashboard" && (
          <Dashboard
            profile={profile}
            activeProfile={activeProfile}
            exports={exports}
            onReview={() => navigate("review", setPage)}
            onCompose={() => navigate("composer", setPage)}
          />
        )}
        {page === "profiles" && <ProfilesPage profiles={profiles} profile={profile} />}
        {page === "calibration" && (
          <CalibrationPage
            onGenerate={() => runAction(generateTemplate)}
            onExtract={() => runAction(extractDefaultProfile)}
          />
        )}
        {page === "review" && profile && (
          <ReviewPage
            profile={profile}
            onBuildReview={() => runAction(() => buildReview(profile.id))}
            onSaveRejects={(ids) => runAction(() => saveRejects(profile.id, ids))}
          />
        )}
        {page === "composer" && (
          <ComposerPage
            profileId={activeProfile?.id ?? "default"}
            onRendered={() => refreshAll()}
          />
        )}
        {page === "templates" && <TemplatesPage profileId={activeProfile?.id ?? "default"} />}
        {page === "exports" && <ExportsPage exports={exports} />}
      </main>
    </div>
  );
}

function Dashboard({
  profile,
  activeProfile,
  exports,
  onReview,
  onCompose
}: {
  profile: ProfileDetail | null;
  activeProfile?: ProfileSummary;
  exports: ExportItem[];
  onReview: () => void;
  onCompose: () => void;
}) {
  const stats = profile?.stats;
  return (
    <div className="page-grid dashboard-grid">
      <section className="hero-panel paper-panel">
        <div className="hero-copy">
          <p className="eyebrow">active handwriting profile</p>
          <h3>{activeProfile?.name ?? "Default"}</h3>
          <p>
            A file-backed handwriting workshop for calibration, crop cleanup, and page rendering.
            The current loop is ready for profile review and composer tuning.
          </p>
          <div className="button-row">
            <button className="primary-button" onClick={onCompose}><Wand2 size={18} /> Compose</button>
            <button className="secondary-button" onClick={onReview}><Scissors size={18} /> Review crops</button>
          </div>
        </div>
        {activeProfile?.contact_sheet_url ? (
          <img className="hero-contact" src={activeProfile.contact_sheet_url} alt="Profile contact sheet preview" />
        ) : (
          <div className="empty-preview"><ImageIcon /> no contact sheet</div>
        )}
      </section>

      <MetricBand stats={stats} />

      <section className="paper-panel checklist-panel">
        <PanelTitle icon={CheckCircle2} title="Next Best Moves" />
        <ol className="task-list">
          <li>Reject broken crops in Glyph Review.</li>
          <li>Check profile stats for missing usable characters.</li>
          <li>Render short samples on a white canvas.</li>
          <li>Only then tune notebook geometry.</li>
        </ol>
      </section>

      <section className="paper-panel recent-panel">
        <PanelTitle icon={Archive} title="Recent Exports" />
        <ImageStrip items={exports.slice(0, 4)} />
      </section>
    </div>
  );
}

function ProfilesPage({ profiles, profile }: { profiles: ProfileSummary[]; profile: ProfileDetail | null }) {
  return (
    <div className="page-grid">
      <section className="section-band">
        {profiles.map((item) => (
          <article className="profile-card" key={item.id}>
            <img src={item.contact_sheet_url} alt={`${item.name} contact sheet`} />
            <div>
              <p className="eyebrow">profile</p>
              <h3>{item.name}</h3>
              <p>{item.usable_glyphs} usable glyphs out of {item.total_glyphs}</p>
              <div className="status-row">
                <span>{item.rejected_glyphs} rejected</span>
                <span>{item.missing_count} missing</span>
              </div>
            </div>
          </article>
        ))}
      </section>
      <section className="paper-panel">
        <PanelTitle icon={BarChart3} title="Coverage" />
        {profile ? <StatsMatrix stats={profile.stats} /> : <EmptyState text="No profile loaded." />}
      </section>
    </div>
  );
}

function CalibrationPage({
  onGenerate,
  onExtract
}: {
  onGenerate: () => void;
  onExtract: () => void;
}) {
  return (
    <div className="page-grid two-column">
      <section className="paper-panel">
        <PanelTitle icon={FileText} title="Print Template" />
        <p className="panel-copy">
          Generate the neutral two-page handwriting calibration sheet, print at 100%, write with black ink, then scan both pages back into `examples/`.
        </p>
        <div className="button-row">
          <button className="primary-button" onClick={onGenerate}><Download size={18} /> Generate PDF</button>
          <a className="secondary-link" href="/media/examples/handwriting-template.pdf" target="_blank">Open current PDF</a>
        </div>
        <div className="template-preview-grid">
          <img src="/media/examples/handwriting-template-page-1.png" alt="Calibration page one preview" />
          <img src="/media/examples/handwriting-template-page-2.png" alt="Calibration page two preview" />
        </div>
      </section>

      <section className="paper-panel">
        <PanelTitle icon={Upload} title="Extract Profile" />
        <p className="panel-copy">
          The current app expects filled scans at `examples/filled-handwriting-page-1.jpg` and `examples/filled-handwriting-page-2.jpg`.
        </p>
        <button className="primary-button" onClick={onExtract}><Sparkles size={18} /> Extract default profile</button>
        <div className="scan-pair">
          <img src="/media/examples/filled-handwriting-page-1.jpg" alt="Filled calibration page one" />
          <img src="/media/examples/filled-handwriting-page-2.jpg" alt="Filled calibration page two" />
        </div>
      </section>
    </div>
  );
}

function ReviewPage({
  profile,
  onBuildReview,
  onSaveRejects
}: {
  profile: ProfileDetail;
  onBuildReview: () => void;
  onSaveRejects: (ids: string[]) => void;
}) {
  const [activeSheet, setActiveSheet] = useState<ReviewSheet | undefined>(profile.review_sheets[0]);
  const [rejectText, setRejectText] = useState(profile.rejects.rejected_field_ids.join("\n"));

  useEffect(() => {
    setActiveSheet(profile.review_sheets[0]);
    setRejectText(profile.rejects.rejected_field_ids.join("\n"));
  }, [profile.id, profile.review_sheets.length, profile.rejects.rejected_field_ids.join("|")]);

  const ids = useMemo(
    () => rejectText.split(/\s+/).map((item) => item.trim()).filter(Boolean),
    [rejectText]
  );

  return (
    <div className="review-layout">
      <section className="paper-panel review-control-panel">
        <PanelTitle icon={Eraser} title="Reject Bad Crops" />
        <p className="panel-copy">Copy field IDs from the sheet into this box. Rejected glyphs are skipped automatically.</p>
        <textarea
          className="reject-box"
          value={rejectText}
          onChange={(event) => setRejectText(event.target.value)}
          spellCheck={false}
        />
        <div className="button-row">
          <button className="primary-button" onClick={() => onSaveRejects(ids)}>Save rejects</button>
          <button className="secondary-button" onClick={onBuildReview}>Rebuild sheets</button>
        </div>
        <div className="mini-stats">
          <span>{ids.length} rejected IDs</span>
          <span>{profile.stats.missing.length} missing labels</span>
        </div>
      </section>

      <section className="paper-panel review-sheet-panel">
        <div className="sheet-tabs">
          {profile.review_sheets.map((sheet) => (
            <button
              key={sheet.kind}
              className={activeSheet?.kind === sheet.kind ? "active" : ""}
              onClick={() => setActiveSheet(sheet)}
            >
              {sheet.kind}
            </button>
          ))}
        </div>
        {activeSheet ? (
          <img className="review-sheet" src={activeSheet.url} alt={`${activeSheet.kind} review sheet`} />
        ) : (
          <EmptyState text="No review sheets yet. Build review sheets first." />
        )}
      </section>
    </div>
  );
}

function ComposerPage({ profileId, onRendered }: { profileId: string; onRendered: () => void }) {
  const [mode, setMode] = useState<"white" | "synthetic" | "real">("white");
  const [text, setText] = useState(sampleText);
  const [seed, setSeed] = useState(7);
  const [width, setWidth] = useState(1200);
  const [height, setHeight] = useState(420);
  const [output, setOutput] = useState("");
  const [debug, setDebug] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function render() {
    setBusy(true);
    setError("");
    try {
      if (mode === "white") {
        const result = await renderHandwriting({
          profile_id: profileId,
          text,
          width,
          height,
          margin: 80,
          line_spacing: 92,
          seed
        });
        setOutput(result.output_url);
        setDebug("");
      } else {
        const result = await renderNotebook({
          profile_id: profileId,
          text,
          template_path: mode === "real" ? "examples/ruled-notebook-left.jpg" : undefined,
          geometry_path: mode === "real" ? "examples/left.geometry.json" : undefined,
          seed
        });
        setOutput(result.output_url);
        setDebug(result.debug_url);
      }
      onRendered();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Render failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="composer-layout">
      <section className="paper-panel input-panel">
        <PanelTitle icon={PenLine} title="Text" />
        <textarea value={text} onChange={(event) => setText(event.target.value)} className="composer-text" />
        <div className="button-row">
          <button className="primary-button" onClick={render} disabled={busy}>
            <Wand2 size={18} /> {busy ? "Rendering" : "Render"}
          </button>
          {output && <a className="secondary-link" href={output} target="_blank">Open image</a>}
        </div>
        {error && <div className="error-banner small"><XCircle size={16} />{error}</div>}
      </section>

      <section className="paper-panel preview-panel">
        <div className="preview-stage">
          {output ? <img src={output} alt="Rendered handwriting output" /> : <EmptyState text="Rendered image appears here." />}
        </div>
        {debug && <a className="debug-link" href={debug} target="_blank">Open debug overlay</a>}
      </section>

      <section className="paper-panel settings-panel">
        <PanelTitle icon={Settings2} title="Controls" />
        <label>Canvas mode</label>
        <div className="segmented">
          <button className={mode === "white" ? "active" : ""} onClick={() => setMode("white")}>White</button>
          <button className={mode === "synthetic" ? "active" : ""} onClick={() => setMode("synthetic")}>Ruled</button>
          <button className={mode === "real" ? "active" : ""} onClick={() => setMode("real")}>Photo</button>
        </div>
        <label>Seed</label>
        <input type="number" value={seed} onChange={(event) => setSeed(Number(event.target.value))} />
        <label>White canvas width</label>
        <input type="number" value={width} onChange={(event) => setWidth(Number(event.target.value))} />
        <label>White canvas height</label>
        <input type="number" value={height} onChange={(event) => setHeight(Number(event.target.value))} />
      </section>
    </div>
  );
}

type CornerKey = "top_left" | "top_right" | "bottom_right" | "bottom_left";
type EditorMode = "corners" | "lines" | "preview";
type DragTarget =
  | { type: "corner"; key: CornerKey }
  | { type: "baseline"; index: number; endpoint: "start" | "end" };

function TemplatesPage({ profileId }: { profileId: string }) {
  const [templates, setTemplates] = useState<NotebookTemplate[]>([]);
  const [activeTemplateId, setActiveTemplateId] = useState("left");
  const [geometry, setGeometry] = useState<TemplateGeometry | null>(null);
  const [mode, setMode] = useState<EditorMode>("corners");
  const [imageSize, setImageSize] = useState({ width: 1, height: 1 });
  const [flatSize, setFlatSize] = useState({ width: 1, height: 1 });
  const [flattenedUrl, setFlattenedUrl] = useState("");
  const [previewUrl, setPreviewUrl] = useState("");
  const [debugUrl, setDebugUrl] = useState("");
  const [selectedLine, setSelectedLine] = useState(0);
  const [dragTarget, setDragTarget] = useState<DragTarget | null>(null);
  const [lineCount, setLineCount] = useState(24);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const activeTemplate = templates.find((template) => template.id === activeTemplateId);
  const imageUrl = mode === "lines" && flattenedUrl ? flattenedUrl : activeTemplate?.image_url ?? "";
  const stageSize = mode === "lines" && flattenedUrl ? flatSize : imageSize;
  const corners = geometry?.page_corners;
  const baselines = geometry?.baselines ?? [];

  useEffect(() => {
    async function loadTemplates() {
      try {
        const items = await listTemplates();
        setTemplates(items);
        if (items[0]) {
          setActiveTemplateId(items[0].id);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load templates.");
      }
    }
    loadTemplates();
  }, []);

  useEffect(() => {
    if (!activeTemplateId) return;
    async function loadGeometry() {
      setError("");
      setMessage("");
      setFlattenedUrl("");
      setPreviewUrl("");
      try {
        const result = await getTemplateGeometry(activeTemplateId);
        setGeometry(result.geometry);
        setSelectedLine(0);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load geometry.");
      }
    }
    loadGeometry();
  }, [activeTemplateId]);

  useEffect(() => {
    if (!geometry || imageSize.width <= 1 || imageSize.height <= 1) return;
    if (geometry.page_corners) return;
    setGeometry((current) => ensureGeometryForSize(current, imageSize));
  }, [geometry, imageSize]);

  function ensureEditableGeometry(base = geometry): TemplateGeometry {
    const next: TemplateGeometry = { ...(base ?? {}) };
    const width = mode === "lines" && flattenedUrl ? flatSize.width : imageSize.width;
    const height = mode === "lines" && flattenedUrl ? flatSize.height : imageSize.height;

    if (!next.page_corners) {
      next.page_corners = {
        top_left: [Math.round(imageSize.width * 0.08), Math.round(imageSize.height * 0.06)],
        top_right: [Math.round(imageSize.width * 0.92), Math.round(imageSize.height * 0.06)],
        bottom_right: [Math.round(imageSize.width * 0.92), Math.round(imageSize.height * 0.94)],
        bottom_left: [Math.round(imageSize.width * 0.08), Math.round(imageSize.height * 0.94)]
      };
    }

    if (!next.baselines || next.baselines.length === 0) {
      const left = Math.round(Number(next.left_margin ?? width * 0.18));
      const right = Math.round(Number(next.right_margin ?? width * 0.88));
      const firstY = Math.round(Number(next.first_baseline_y ?? height * 0.18));
      const spacing = Number(next.line_spacing ?? height * 0.035);
      const count = Math.max(2, Math.min(40, Math.round(Number(next.line_count ?? lineCount))));
      next.baselines = Array.from({ length: count }, (_, index) => {
        const y = Math.round(firstY + index * spacing);
        return { x_start: left, y_start: y, x_end: right, y_end: y };
      });
    }

    next.page_width = Math.round(width);
    next.page_height = Math.round(height);
    return next;
  }

  function updateGeometry(updater: (current: TemplateGeometry) => TemplateGeometry) {
    setGeometry((current) => updater(ensureEditableGeometry(current)));
  }

  async function saveGeometry() {
    if (!geometry) return;
    setError("");
    try {
      const next = ensureEditableGeometry();
      await saveTemplateGeometry(activeTemplateId, next);
      setGeometry(next);
      setMessage("Geometry saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save geometry.");
    }
  }

  async function buildFlattenedPreview() {
    setError("");
    try {
      const next = ensureEditableGeometry();
      const result = await flattenTemplate(activeTemplateId, next);
      setGeometry(next);
      setFlattenedUrl(result.url);
      setFlatSize({ width: Number(result.width), height: Number(result.height) });
      setMode("lines");
      setMessage("Flattened preview ready. Adjust the green baselines here.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not flatten page.");
    }
  }

  async function renderPreview() {
    setError("");
    try {
      const next = ensureEditableGeometry();
      const result = await previewTemplate(activeTemplateId, {
        geometry: next,
        profile_id: profileId,
        text: "Hello there, this is a notebook alignment test. The words should sit on the ruled lines.",
        seed: 7
      });
      setGeometry(next);
      setPreviewUrl(result.output_url);
      setDebugUrl(result.debug_url);
      setMode("preview");
      setMessage("Preview rendered.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not render preview.");
    }
  }

  function generateEvenLines() {
    updateGeometry((current) => {
      const width = flatSize.width || current.page_width || imageSize.width;
      const height = flatSize.height || current.page_height || imageSize.height;
      const existing = current.baselines ?? [];
      const first = existing[0] ?? {
        x_start: Math.round(width * 0.18),
        y_start: Math.round(height * 0.16),
        x_end: Math.round(width * 0.88),
        y_end: Math.round(height * 0.16)
      };
      const last = existing[existing.length - 1] ?? {
        x_start: Math.round(width * 0.18),
        y_start: Math.round(height * 0.88),
        x_end: Math.round(width * 0.88),
        y_end: Math.round(height * 0.88)
      };
      const count = Math.max(2, Math.min(60, lineCount));
      return {
        ...current,
        page_width: Math.round(width),
        page_height: Math.round(height),
        baselines: Array.from({ length: count }, (_, index) => {
          const t = count === 1 ? 0 : index / (count - 1);
          return {
            x_start: lerp(first.x_start, last.x_start, t),
            y_start: lerp(first.y_start, last.y_start, t),
            x_end: lerp(first.x_end, last.x_end, t),
            y_end: lerp(first.y_end, last.y_end, t)
          };
        })
      };
    });
  }

  function addLineAfterSelected() {
    updateGeometry((current) => {
      const lines = [...(current.baselines ?? [])];
      const index = Math.max(0, Math.min(selectedLine, lines.length - 1));
      const currentLine = lines[index] ?? {
        x_start: 80,
        y_start: 120,
        x_end: 420,
        y_end: 120
      };
      const nextLine = lines[index + 1];
      const inserted = nextLine
        ? {
            x_start: (currentLine.x_start + nextLine.x_start) / 2,
            y_start: (currentLine.y_start + nextLine.y_start) / 2,
            x_end: (currentLine.x_end + nextLine.x_end) / 2,
            y_end: (currentLine.y_end + nextLine.y_end) / 2
          }
        : {
            ...currentLine,
            y_start: currentLine.y_start + 24,
            y_end: currentLine.y_end + 24
          };
      lines.splice(index + 1, 0, inserted);
      setSelectedLine(index + 1);
      return { ...current, baselines: lines };
    });
  }

  function deleteSelectedLine() {
    updateGeometry((current) => {
      const lines = [...(current.baselines ?? [])];
      if (lines.length <= 1) return current;
      lines.splice(selectedLine, 1);
      setSelectedLine(Math.max(0, selectedLine - 1));
      return { ...current, baselines: lines };
    });
  }

  function clientPointToSvg(clientX: number, clientY: number, element: SVGSVGElement): Point {
    const rect = element.getBoundingClientRect();
    const x = ((clientX - rect.left) / rect.width) * stageSize.width;
    const y = ((clientY - rect.top) / rect.height) * stageSize.height;
    return [Math.round(clamp(x, 0, stageSize.width)), Math.round(clamp(y, 0, stageSize.height))];
  }

  function handleMove(event: React.MouseEvent<SVGSVGElement>) {
    if (!dragTarget) return;
    const [x, y] = clientPointToSvg(event.clientX, event.clientY, event.currentTarget);
    applyDragPoint(x, y);
  }

  function handleTouchMove(event: React.TouchEvent<SVGSVGElement>) {
    if (!dragTarget) return;
    const touch = event.touches[0];
    if (!touch) return;
    event.preventDefault();
    const [x, y] = clientPointToSvg(touch.clientX, touch.clientY, event.currentTarget);
    applyDragPoint(x, y);
  }

  function applyDragPoint(x: number, y: number) {
    const target = dragTarget;
    if (!target) return;
    updateGeometry((current) => {
      if (target.type === "corner") {
        return {
          ...current,
          page_corners: {
            ...(current.page_corners ?? ensureEditableGeometry(current).page_corners!),
            [target.key]: [x, y]
          }
        };
      }

      const lines = [...(current.baselines ?? [])];
      const line = lines[target.index];
      if (!line) return current;
      lines[target.index] =
        target.endpoint === "start"
          ? { ...line, x_start: x, y_start: y }
          : { ...line, x_end: x, y_end: y };
      return { ...current, baselines: lines };
    });
  }

  return (
    <div className="alignment-workspace">
      <section className="paper-panel alignment-toolbar">
        <PanelTitle icon={Grid3X3} title="Notebook Alignment Editor" />
        <div className="template-picker">
          <label>Template</label>
          <select value={activeTemplateId} onChange={(event) => setActiveTemplateId(event.target.value)}>
            {templates.map((template) => (
              <option key={template.id} value={template.id}>{template.name}</option>
            ))}
          </select>
        </div>
        <div className="segmented">
          <button className={mode === "corners" ? "active" : ""} onClick={() => setMode("corners")}>Corners</button>
          <button className={mode === "lines" ? "active" : ""} onClick={() => setMode("lines")}>Lines</button>
          <button className={mode === "preview" ? "active" : ""} onClick={() => setMode("preview")}>Preview</button>
        </div>
        <div className="alignment-actions">
          <button className="secondary-button" onClick={buildFlattenedPreview}><Copy size={17} /> Flatten</button>
          <button className="secondary-button" onClick={saveGeometry}>Save Geometry</button>
          <button className="primary-button" onClick={renderPreview}><Wand2 size={17} /> Test Render</button>
        </div>
        {message && <p className="success-note">{message}</p>}
        {error && <div className="error-banner small"><XCircle size={16} />{error}</div>}
      </section>

      <section className="paper-panel alignment-stage-panel">
        <div className="alignment-stage">
          {mode === "preview" && previewUrl ? (
            <img src={previewUrl} alt="Notebook render preview" />
          ) : (
            <>
              <img
                src={imageUrl}
                alt="Notebook alignment target"
                onLoad={(event) => {
                  const image = event.currentTarget;
                  const size = { width: image.naturalWidth, height: image.naturalHeight };
                  if (mode === "lines" && flattenedUrl) {
                    setFlatSize(size);
                  } else {
                    setImageSize(size);
                  }
                  setGeometry((current) => ensureGeometryForSize(current, size));
                }}
              />
              <svg
                className="alignment-overlay"
                viewBox={`0 0 ${stageSize.width} ${stageSize.height}`}
                onMouseMove={handleMove}
                onMouseUp={() => setDragTarget(null)}
                onMouseLeave={() => setDragTarget(null)}
                onTouchMove={handleTouchMove}
                onTouchEnd={() => setDragTarget(null)}
              >
                {mode === "corners" && corners && (
                  <CornerOverlay corners={corners} onDragStart={(key) => setDragTarget({ type: "corner", key })} />
                )}
                {mode === "lines" && (
                  <BaselineOverlay
                    baselines={baselines}
                    selectedLine={selectedLine}
                    onSelect={setSelectedLine}
                    onDragStart={(index, endpoint) => setDragTarget({ type: "baseline", index, endpoint })}
                  />
                )}
              </svg>
            </>
          )}
        </div>
        {mode === "preview" && debugUrl && <a className="debug-link" href={debugUrl} target="_blank">Open debug baseline overlay</a>}
      </section>

      <section className="paper-panel alignment-side-panel">
        {mode === "corners" ? (
          <>
            <PanelTitle icon={ImageIcon} title="Page Corners" />
            <p className="panel-copy">Drag the four orange handles onto the physical page corners in the original photo.</p>
            <CornerReadout corners={corners} />
          </>
        ) : (
          <>
            <PanelTitle icon={PenLine} title="Baselines" />
            <p className="panel-copy">Drag green endpoints. Each ruled line is independent, so uneven spacing is okay.</p>
            <label>Line count</label>
            <input type="number" value={lineCount} min={2} max={60} onChange={(event) => setLineCount(Number(event.target.value))} />
            <div className="button-row">
              <button className="secondary-button" onClick={generateEvenLines}>Generate between first/last</button>
              <button className="secondary-button" onClick={addLineAfterSelected}>Add after selected</button>
              <button className="secondary-button" onClick={deleteSelectedLine}>Delete selected</button>
            </div>
            <div className="line-list">
              {baselines.map((line, index) => (
                <button
                  key={index}
                  className={selectedLine === index ? "active" : ""}
                  onClick={() => setSelectedLine(index)}
                >
                  {index + 1}. ({Math.round(line.y_start)} → {Math.round(line.y_end)})
                </button>
              ))}
            </div>
          </>
        )}
        <details className="json-details">
          <summary>Geometry JSON</summary>
          <pre>{JSON.stringify(ensureEditableGeometry(), null, 2)}</pre>
        </details>
      </section>
    </div>
  );
}

function CornerOverlay({
  corners,
  onDragStart
}: {
  corners: NonNullable<TemplateGeometry["page_corners"]>;
  onDragStart: (key: CornerKey) => void;
}) {
  const points = [corners.top_left, corners.top_right, corners.bottom_right, corners.bottom_left];
  return (
    <g className="corner-overlay">
      <polygon points={points.map((point) => point.join(",")).join(" ")} />
      {(Object.keys(corners) as CornerKey[]).map((key) => (
        <g key={key}>
          <circle
            className="hit-area"
            cx={corners[key][0]}
            cy={corners[key][1]}
            r="160"
            onMouseDown={() => onDragStart(key)}
            onTouchStart={() => onDragStart(key)}
          />
          <circle className="handle-dot" cx={corners[key][0]} cy={corners[key][1]} r="42" />
          <text x={corners[key][0] + 70} y={corners[key][1] - 50}>{cornerLabel(key)}</text>
        </g>
      ))}
    </g>
  );
}

function BaselineOverlay({
  baselines,
  selectedLine,
  onSelect,
  onDragStart
}: {
  baselines: BaselineSegment[];
  selectedLine: number;
  onSelect: (index: number) => void;
  onDragStart: (index: number, endpoint: "start" | "end") => void;
}) {
  return (
    <g className="baseline-overlay">
      {baselines.map((line, index) => (
        <g key={index} className={selectedLine === index ? "selected" : ""} onMouseDown={() => onSelect(index)}>
          <line x1={line.x_start} y1={line.y_start} x2={line.x_end} y2={line.y_end} />
          <circle
            className="hit-area"
            cx={line.x_start}
            cy={line.y_start}
            r="80"
            onMouseDown={() => onDragStart(index, "start")}
            onTouchStart={() => onDragStart(index, "start")}
          />
          <circle className="handle-dot" cx={line.x_start} cy={line.y_start} r="28" />
          <circle
            className="hit-area"
            cx={line.x_end}
            cy={line.y_end}
            r="80"
            onMouseDown={() => onDragStart(index, "end")}
            onTouchStart={() => onDragStart(index, "end")}
          />
          <circle className="handle-dot" cx={line.x_end} cy={line.y_end} r="28" />
          <text x={line.x_start - 92} y={line.y_start + 18}>{index + 1}</text>
        </g>
      ))}
    </g>
  );
}

function CornerReadout({ corners }: { corners?: TemplateGeometry["page_corners"] }) {
  if (!corners) return <EmptyState text="No corner points yet." />;
  return (
    <div className="corner-readout">
      {(Object.keys(corners) as CornerKey[]).map((key) => (
        <span key={key}>{cornerLabel(key)}: {corners[key][0]}, {corners[key][1]}</span>
      ))}
    </div>
  );
}

function ensureGeometryForSize(current: TemplateGeometry | null, size: { width: number; height: number }): TemplateGeometry {
  const next: TemplateGeometry = { ...(current ?? {}) };
  if (!next.page_corners) {
    next.page_corners = {
      top_left: [Math.round(size.width * 0.08), Math.round(size.height * 0.06)],
      top_right: [Math.round(size.width * 0.92), Math.round(size.height * 0.06)],
      bottom_right: [Math.round(size.width * 0.92), Math.round(size.height * 0.94)],
      bottom_left: [Math.round(size.width * 0.08), Math.round(size.height * 0.94)]
    };
  }
  if (!next.baselines || next.baselines.length === 0) {
    const left = Math.round(Number(next.left_margin ?? size.width * 0.18));
    const right = Math.round(Number(next.right_margin ?? size.width * 0.88));
    const firstY = Math.round(Number(next.first_baseline_y ?? size.height * 0.18));
    const spacing = Number(next.line_spacing ?? size.height * 0.035);
    const count = Math.max(2, Math.min(40, Math.round(Number(next.line_count ?? 24))));
    next.baselines = Array.from({ length: count }, (_, index) => {
      const y = Math.round(firstY + index * spacing);
      return { x_start: left, y_start: y, x_end: right, y_end: y };
    });
  }
  next.page_width = Math.round(size.width);
  next.page_height = Math.round(size.height);
  return next;
}

function cornerLabel(key: CornerKey) {
  return key.replace("_", " ");
}

function lerp(a: number, b: number, t: number) {
  return Math.round(a + (b - a) * t);
}

function clamp(value: number, min: number, max: number) {
  return Math.max(min, Math.min(max, value));
}

function ExportsPage({ exports }: { exports: ExportItem[] }) {
  return (
    <section className="section-band export-grid">
      {exports.length ? exports.map((item) => (
        <article className="export-card" key={item.path}>
          <img src={item.url} alt={item.name} />
          <div>
            <strong>{item.name}</strong>
            <a href={item.url} target="_blank">Open</a>
          </div>
        </article>
      )) : <EmptyState text="No exports yet. Render something from Composer." />}
    </section>
  );
}

function MetricBand({ stats }: { stats?: ProfileDetail["stats"] }) {
  const metrics = [
    ["usable", stats?.usable_glyphs ?? 0],
    ["total", stats?.total_glyphs ?? 0],
    ["rejected", stats?.rejected_glyphs ?? 0],
    ["missing", stats?.missing.length ?? 0]
  ];
  return (
    <section className="metric-band">
      {metrics.map(([label, value]) => (
        <div className="metric" key={label}>
          <strong>{value}</strong>
          <span>{label}</span>
        </div>
      ))}
    </section>
  );
}

function StatsMatrix({ stats }: { stats: ProfileDetail["stats"] }) {
  return (
    <div className="stats-matrix">
      {Object.entries(stats.kinds).map(([kind, items]) => (
        <div className="stats-kind" key={kind}>
          <h4>{kind}</h4>
          <div className="glyph-chips">
            {items.map((item) => (
              <span className={item.usable === 0 ? "missing" : ""} key={`${kind}-${item.label}`}>
                {item.label}: {item.usable}
              </span>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function ImageStrip({ items }: { items: ExportItem[] }) {
  if (!items.length) return <EmptyState text="No recent exports." />;
  return (
    <div className="image-strip">
      {items.map((item) => <img key={item.path} src={item.url} alt={item.name} />)}
    </div>
  );
}

function PanelTitle({ icon: Icon, title }: { icon: LucideIcon; title: string }) {
  return (
    <div className="panel-title">
      <Icon size={20} />
      <h3>{title}</h3>
    </div>
  );
}

function EmptyState({ text }: { text: string }) {
  return (
    <div className="empty-state">
      <Sparkles size={22} />
      <span>{text}</span>
    </div>
  );
}

function DoodleBackdrop() {
  return (
    <div className="doodle-backdrop" aria-hidden="true">
      <span className="doodle-star">✦</span>
      <span className="doodle-loop">⌁</span>
      <span className="doodle-cross">×</span>
    </div>
  );
}

function pageTitle(page: PageId) {
  return {
    dashboard: "Desk Overview",
    profiles: "Profiles",
    calibration: "Calibration",
    review: "Glyph Review",
    composer: "Composer",
    templates: "Notebook Templates",
    exports: "Exports"
  }[page];
}

function routeFromHash(): PageId {
  const hash = window.location.hash.replace("#", "");
  return navItems.some((item) => item.id === hash) ? (hash as PageId) : "dashboard";
}

function navigate(page: PageId, setPage: (page: PageId) => void) {
  window.location.hash = page;
  setPage(page);
}
