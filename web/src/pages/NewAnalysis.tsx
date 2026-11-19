import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useCreateSession, useSamples } from "@/api/hooks";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { Segmented } from "@/components/ui/segmented";

type Source = "sample" | "upload";
const SOURCES = [{ value: "sample", label: "Sample" }, { value: "upload", label: "Upload CSV" }] as const;

export function NewAnalysis() {
  const navigate = useNavigate();
  const samples = useSamples();
  const create = useCreateSession();
  const [source, setSource] = useState<Source>("sample");
  const [sampleId, setSampleId] = useState<string>();
  const [file, setFile] = useState<File | null>(null);
  const [task, setTask] = useState<string>();
  const [title, setTitle] = useState("");
  const [reviewer, setReviewer] = useState("");
  const [guardrails, setGuardrails] = useState(true);
  const [formError, setFormError] = useState("");

  const sample = samples.data?.find((s) => s.id === sampleId) ?? samples.data?.[0];
  // The task defaults to the sample's description until the user edits it.
  const taskValue = task ?? (source === "sample" ? sample?.task_context ?? "" : "");

  const changeSource = (next: Source) => {
    setSource(next);
    setTask(undefined);
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    setFormError("");
    const form = new FormData();
    if (source === "sample") {
      if (!sample) return setFormError("No sample is available.");
      form.append("sample", sample.id);
    } else {
      if (!file) return setFormError("Choose a CSV file first.");
      form.append("file", file);
    }
    form.append("title", title);
    form.append("task_context", taskValue);
    form.append("reviewer", reviewer);
    form.append("guardrails", String(guardrails));
    create.mutate(form, { onSuccess: (id) => navigate(`/sessions/${id}`) });
  }

  const error = formError || create.error?.message || samples.error?.message;
  return (
    <Card>
      <CardHeader title="New analysis"
        description="The agent proposes behavior labels, you review them, and the agent writes the coaching report from your labels. Everything runs on this computer." />
      <form onSubmit={submit} className="space-y-4">
        <Segmented label="Discussion source" value={source} options={SOURCES} onChange={changeSource} />
        {source === "sample" ? (
          <Field label="Sample discussion">
            <Select value={sample?.id ?? ""} onChange={(e) => { setSampleId(e.target.value); setTask(undefined); }}>
              {samples.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </Select>
          </Field>
        ) : (
          <Field label="CSV file" hint={<>Columns <code>speaker</code> and <code>text</code>, 3 to 6 speakers.</>}>
            <Input type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </Field>
        )}
        <Field label="Title" hint="Shown in the analysis list. Leave empty to use the sample or file name.">
          <Input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={120} autoComplete="off"
            placeholder={source === "sample" ? sample?.name : file?.name.replace(/\.csv$/i, "")} />
        </Field>
        <Field label="Task description">
          <Textarea rows={2} value={taskValue} onChange={(e) => setTask(e.target.value)}
            placeholder="What is the group discussing or trying to decide?" />
        </Field>
        <Field label="Reviewer name (one word)">
          <Input className="max-w-64" value={reviewer} onChange={(e) => setReviewer(e.target.value)}
            autoComplete="off" placeholder="e.g. ting" required />
        </Field>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={guardrails} onChange={(e) => setGuardrails(e.target.checked)} className="size-4 accent-primary" />
          Safety guardrails on
        </label>
        {!guardrails && (
          <Alert variant="warning">
            Guardrails off: names stay in the text, report checks are skipped, and the model loses its prompt-injection
            defenses. Use this only to compare behavior.
          </Alert>
        )}
        <Button type="submit" variant="primary" disabled={create.isPending}>
          {create.isPending ? "Starting…" : "Start analysis"}
        </Button>
        {error && <Alert>{error}</Alert>}
      </form>
    </Card>
  );
}
