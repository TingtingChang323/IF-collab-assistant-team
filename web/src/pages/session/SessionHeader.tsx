import { ChevronLeft, MoreHorizontal, Pencil, RotateCcw, ShieldOff, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useDeleteSession, useRenameSession, useRerunSession } from "@/api/hooks";
import type { Session } from "@/api/types";
import { StatusBadge } from "@/components/StatusBadge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent } from "@/components/ui/dialog";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/field";
import { formatTime } from "@/lib/sessions";

type DialogKind = "rename" | "delete" | null;

export function SessionHeader({ session }: { session: Session }) {
  const navigate = useNavigate();
  const rerun = useRerunSession(session.id);
  const [dialog, setDialog] = useState<DialogKind>(null);
  const running = session.run_status === "running";

  return (
    <header className="space-y-3">
      <Link to="/" className="inline-flex items-center gap-1 text-sm font-medium text-muted-foreground hover:text-primary">
        <ChevronLeft aria-hidden className="size-4" />All analyses
      </Link>
      {session.pair && (
        <Link className="ml-4 text-sm font-semibold text-primary underline"
          to={session.pair.phase === "before"
            ? `/compare?before=${session.id}&after=${session.pair.peer_id}`
            : `/compare?before=${session.pair.peer_id}&after=${session.id}`}>
          Open paired comparison
        </Link>
      )}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="page-title [overflow-wrap:anywhere]">{session.title}</h1>
          <p className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-muted-foreground">
            <StatusBadge session={session} />
            <time dateTime={session.created}>{formatTime(session.created)}</time>
            <span aria-hidden>·</span>
            <span>{session.source}</span>
            {session.parent && <><span aria-hidden>·</span><Link to={`/sessions/${session.parent}`} className="underline hover:text-foreground">Re-run of an earlier analysis</Link></>}
          </p>
        </div>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button size="md" className="px-3" aria-label="Analysis actions"><MoreHorizontal /></Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent>
            <DropdownMenuItem onSelect={() => setDialog("rename")}><Pencil />Rename</DropdownMenuItem>
            <DropdownMenuItem disabled={rerun.isPending}
              onSelect={() => rerun.mutate(undefined, { onSuccess: (id) => navigate(`/sessions/${id}`) })}>
              <RotateCcw />Re-run with current codebook
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem disabled={running} onSelect={() => setDialog("delete")} className="text-destructive-foreground">
              <Trash2 />Delete
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
      {!session.guardrails && (
        <div className="flex flex-wrap gap-1.5">
          <span className="inline-flex items-center gap-1 rounded-full bg-warning px-2 py-px text-xs font-semibold text-warning-foreground">
            <ShieldOff className="size-3" aria-hidden />Guardrails off
          </span>
        </div>
      )}
      {rerun.error && <Alert>{rerun.error.message}</Alert>}
      <Dialog open={dialog !== null} onOpenChange={(open) => !open && setDialog(null)}>
        {dialog === "rename" && <RenameDialog session={session} onDone={() => setDialog(null)} />}
        {dialog === "delete" && <DeleteDialog session={session} onDone={() => navigate("/")} />}
      </Dialog>
    </header>
  );
}

function RenameDialog({ session, onDone }: { session: Session; onDone: () => void }) {
  const rename = useRenameSession(session.id);
  const [title, setTitle] = useState(session.title);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    rename.mutate(title, { onSuccess: onDone });
  };
  return (
    <DialogContent title="Rename analysis">
      <form onSubmit={submit} className="space-y-3">
        <Input aria-label="Title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={120} autoFocus required />
        {rename.error && <Alert>{rename.error.message}</Alert>}
        <div className="flex justify-end gap-2">
          <DialogClose asChild><Button>Cancel</Button></DialogClose>
          <Button type="submit" variant="primary" disabled={rename.isPending || !title.trim()}>Save</Button>
        </div>
      </form>
    </DialogContent>
  );
}

function DeleteDialog({ session, onDone }: { session: Session; onDone: () => void }) {
  const del = useDeleteSession(session.id);
  return (
    <DialogContent title="Delete this analysis?"
      description="The transcript, labels, your review, and the report are removed from this computer. This cannot be undone."
      footer={<>
        <DialogClose asChild><Button>Cancel</Button></DialogClose>
        <Button className="bg-destructive text-destructive-foreground hover:opacity-90" disabled={del.isPending}
          onClick={() => del.mutate(undefined, { onSuccess: onDone })}>Delete</Button>
      </>}>
      <p className="text-sm font-medium [overflow-wrap:anywhere]">{session.title}</p>
      {del.error && <Alert className="mt-3">{del.error.message}</Alert>}
    </DialogContent>
  );
}
