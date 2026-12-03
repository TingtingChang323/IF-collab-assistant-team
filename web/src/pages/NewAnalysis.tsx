import { Files, ShieldAlert, ShieldCheck, Upload, type LucideIcon } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { useCreateSession, useCreateSessionPair } from "@/api/hooks";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input, Textarea } from "@/components/ui/field";
import { cn } from "@/lib/utils";

type Source = "upload" | "pair";
const SOURCES: { value: Source; icon: LucideIcon; title: string; text: string }[] = [
  { value: "upload", icon: Upload, title: "Upload a CSV", text: "One transcript with 3 to 7 speakers." },
  { value: "pair", icon: Files, title: "Upload before and after", text: "Two discussions with the same speakers." },
];

export function NewAnalysis() {
  const navigate = useNavigate();
  const create = useCreateSession();
  const createPair = useCreateSessionPair();
  const [source, setSource] = useState<Source>("upload");
  const [file, setFile] = useState<File | null>(null);
  const [before, setBefore] = useState<File | null>(null);
  const [after, setAfter] = useState<File | null>(null);
  const [task, setTask] = useState("");
  const [title, setTitle] = useState("");
  const [reviewer, setReviewer] = useState("");
  const [guardrails, setGuardrails] = useState(true);
  const [formError, setFormError] = useState("");

  const changeSource = (next: Source) => {
    setSource(next);
    setFile(null);
    setBefore(null);
    setAfter(null);
    setFormError("");
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    setFormError("");
    const form = new FormData();
    if (source === "pair") {
      if (!before || !after) return setFormError("Choose both CSV files.");
      form.append("before", before);
      form.append("after", after);
      form.append("title", title);
      form.append("task_context", task);
      form.append("reviewer", reviewer);
      createPair.mutate(form, { onSuccess: (ids) => navigate(`/compare?before=${ids.before}&after=${ids.after}`) });
      return;
    }
    if (!file) return setFormError("Choose a CSV file first.");
    form.append("file", file);
    form.append("title", title);
    form.append("task_context", task);
    form.append("reviewer", reviewer);
    form.append("guardrails", String(guardrails));
    create.mutate(form, { onSuccess: (id) => navigate(`/sessions/${id}`) });
  }

  const pending = create.isPending || createPair.isPending;
  const error = formError || (source === "pair" ? createPair.error?.message : create.error?.message);
  return (
    <div className="space-y-5">
      <header>
        <h1 className="page-title">New analysis</h1>
        <p className="page-description">Upload a transcript and enter the context your group was given.</p>
      </header>

      <div className="grid items-start gap-4 md:grid-cols-[minmax(0,1fr)_14rem]">
        <Card>
          <form onSubmit={submit} className="space-y-8">
            <Step title="Discussion source">
              <div role="radiogroup" aria-label="Discussion source" className="grid gap-3 sm:grid-cols-2">
                {SOURCES.map(({ value, icon: Icon, title: label, text }) => (
                  <label key={value} className={cn("flex cursor-pointer gap-3 rounded-md border p-3.5 transition-colors",
                    "has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-primary",
                    source === value ? "border-primary bg-selection" : "hover:bg-muted")}>
                    <input type="radio" name="source" value={value} checked={source === value}
                      onChange={() => changeSource(value)} className="sr-only" />
                    <Icon aria-hidden className="mt-0.5 size-5 shrink-0 text-primary" />
                    <span className="text-sm">
                      <span className="block font-semibold">{label}</span>
                      <span className="mt-0.5 block text-muted-foreground">{text}</span>
                    </span>
                  </label>
                ))}
              </div>
              {source === "pair" ? (
                <>
                  <Field label="Before CSV" hint="Use the same anonymous speaker ID for each person in both files.">
                    <Input type="file" accept=".csv,text/csv" required onChange={(e) => setBefore(e.target.files?.[0] ?? null)} />
                  </Field>
                  <Field label="After CSV">
                    <Input type="file" accept=".csv,text/csv" required onChange={(e) => setAfter(e.target.files?.[0] ?? null)} />
                  </Field>
                </>
              ) : (
                <Field label="CSV file" hint={<>Columns <code>speaker</code> and <code>text</code>.</>}>
                  <Input type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
                </Field>
              )}
              <Field label="Task description" hint="What the group is discussing or trying to decide. The agent reads it as context.">
                <Textarea rows={2} value={task} onChange={(e) => setTask(e.target.value)}
                  placeholder="e.g. Should the city close downtown streets to cars on weekends?" />
              </Field>
              <Field label={source === "pair" ? "Pair title" : "Title"}
                hint={source === "pair" ? "Both analyses use this title with a before or after label." : "Leave empty to use the file name."}>
                <Input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={source === "pair" ? 111 : 120}
                  required={source === "pair"} autoComplete="off"
                  placeholder={source === "pair" ? "e.g. Library discussion workshop" : file?.name.replace(/\.csv$/i, "")} />
              </Field>
            </Step>

            <Step title="Review and safety">
              <Field label="Reviewer name (one word)" hint="Saved with your review, so later changes can be traced.">
                <Input className="max-w-64" value={reviewer} onChange={(e) => setReviewer(e.target.value)}
                  autoComplete="off" placeholder="e.g. ting" required />
              </Field>
              {source === "pair"
                ? <p className="text-sm text-muted-foreground">Safety guardrails are on for paired uploads. Use IDs such as Speaker A through Speaker G and remove any real names from the discussion text.</p>
                : <GuardrailsToggle on={guardrails} onChange={setGuardrails} />}
            </Step>

            <div className="flex flex-col gap-3 border-t pt-6 sm:flex-row sm:items-center sm:justify-end">
              {error && <Alert className="sm:mr-auto">{error}</Alert>}
              <Button type="submit" variant="primary" size="lg" disabled={pending}>
                {pending ? (source === "pair" ? "Uploading…" : "Starting…")
                  : source === "pair" ? "Upload both discussions" : "Start analysis"}
              </Button>
            </div>
          </form>
        </Card>
        <aside className="rounded-lg border bg-card p-4" aria-labelledby="upload-guide">
          <h2 id="upload-guide" className="text-sm font-semibold">Before you start</h2>
          <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
            Uploaded CSV files need speaker and text columns and 3 to 7 speakers.
          </p>
        </aside>
      </div>
    </div>
  );
}

function Step({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="min-w-0 space-y-4">
      <legend className="mb-4 text-lg font-semibold">{title}</legend>
      {children}
    </fieldset>
  );
}

/** The guardrails switch. Turning it off is allowed (the with/without demo) but made hard to miss. */
function GuardrailsToggle({ on, onChange }: { on: boolean; onChange: (on: boolean) => void }) {
  const Icon = on ? ShieldCheck : ShieldAlert;
  return (
    <label className={cn("flex cursor-pointer items-start gap-3 rounded-md border p-4 transition-colors",
      "has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-primary",
      on ? "bg-muted/60" : "border-warning-foreground/40 bg-warning")}>
      <Icon aria-hidden className={cn("mt-0.5 size-5 shrink-0", on ? "text-success" : "text-warning-foreground")} />
      <span className="min-w-0 flex-1 text-sm">
        <span className="block font-semibold">Safety guardrails {on ? "on" : "off"}</span>
        <span className={cn("mt-0.5 block", on ? "text-muted-foreground" : "text-warning-foreground")}>
          {on ? "Names are removed, the model is defended against prompt injection, and every report is checked."
            : "Names stay in the text, report checks are skipped, and the model loses its prompt-injection defenses. Use this only to compare."}
        </span>
      </span>
      <input type="checkbox" role="switch" checked={on} onChange={(e) => onChange(e.target.checked)} className="peer sr-only" />
      <span aria-hidden className="relative mt-0.5 h-6 w-11 shrink-0 rounded-full bg-border transition-colors peer-checked:bg-success
        after:absolute after:top-0.5 after:left-0.5 after:size-5 after:rounded-full after:bg-white after:shadow after:transition-transform
        peer-checked:after:translate-x-5" />
    </label>
  );
}
