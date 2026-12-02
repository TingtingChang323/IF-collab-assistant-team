import { Download } from "lucide-react";
import { useRef } from "react";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";

export function ReportTab({ sessionId }: { sessionId: string }) {
  const frame = useRef<HTMLIFrameElement>(null);
  const url = `/api/sessions/${sessionId}/report.html`;

  // Same-origin (sandbox keeps scripts off), so the frame can grow to its content instead of scrolling twice.
  const fitToContent = () => {
    const doc = frame.current?.contentDocument;
    if (frame.current && doc?.body) frame.current.style.height = `${doc.documentElement.scrollHeight + 8}px`;
  };

  return (
    <Card>
      <CardHeader title="Coach report"
        description="Includes the discussion summary, coaching feedback, and an evidence appendix."
        action={<a className={buttonVariants()} href={`${url}?download=true`}><Download aria-hidden />Download HTML</a>} />
      <iframe ref={frame} src={url} title="Coach report" sandbox="allow-same-origin" onLoad={fitToContent}
        className="block h-[900px] w-full rounded-md border bg-white" />
    </Card>
  );
}
