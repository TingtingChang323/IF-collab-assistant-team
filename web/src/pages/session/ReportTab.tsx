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
        description="The report ends with an appendix of every labeled utterance, its evidence, and the reasoning. The downloaded file includes it."
        action={<a className={buttonVariants()} href={`${url}?download=true`}><Download aria-hidden />Download HTML</a>} />
      <iframe ref={frame} src={url} title="Coach report" sandbox="allow-same-origin" onLoad={fitToContent}
        className="h-[900px] w-full rounded-lg border bg-white" />
    </Card>
  );
}
