import { Download, ListChecks } from "lucide-react";
import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";

export function ReportTab({ sessionId, onOpenPlan }: { sessionId: string; onOpenPlan: () => void }) {
  const frame = useRef<HTMLIFrameElement>(null);
  const observer = useRef<ResizeObserver>();
  const url = `/api/sessions/${sessionId}/report.html`;
  useEffect(() => () => observer.current?.disconnect(), []);

  // Same-origin (sandbox keeps scripts off), so the frame can grow to its content instead of scrolling twice.
  const fitToContent = () => {
    observer.current?.disconnect();
    const iframe = frame.current;
    const body = iframe?.contentDocument?.body;
    if (!iframe || !body) return;
    const resize = () => { iframe.style.height = `${body.offsetHeight + 72}px`; };
    resize();
    observer.current = new ResizeObserver(resize);
    observer.current.observe(body);
  };

  return (
    <Card>
      <CardHeader title="Coach report"
        description="Start with the overview and next action. Expand the evidence when you need it."
        action={<a className={buttonVariants()} href={`${url}?download=true`}><Download aria-hidden />Download HTML</a>} />
      <div className="mb-4 flex flex-wrap gap-2 border-y py-3">
        <Button variant="primary" onClick={onOpenPlan}><ListChecks aria-hidden />Open coaching plan</Button>
        <Link to={`/compare?before=${sessionId}`} className={buttonVariants()}>Compare with another discussion</Link>
      </div>
      <iframe ref={frame} src={url} title="Coach report" sandbox="allow-same-origin" onLoad={fitToContent}
        className="block h-[900px] w-full rounded-md border bg-white" />
    </Card>
  );
}
