import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { apiFetch, download, getJson } from "./api";

type Job = { id: number; status: "pending" | "processing" | "completed" | "failed"; total_rows: number; loaded_rows: number; failed_rows: number };
const finished = (job?: Job) => job?.status === "completed" || job?.status === "failed";

export default function Upload() {
  const [file, setFile] = useState<File | null>(null);
  const [jobId, setJobId] = useState<number | null>(null);
  const queryClient = useQueryClient();

  const send = useMutation({
    mutationFn: async (chosen: File) => {
      const body = new FormData();
      body.append("file", chosen);
      return (await apiFetch("/ingest/uploads", { method: "POST", body })).json() as Promise<{ id: number }>;
    },
    onSuccess: ({ id }) => setJobId(id),
  });

  const { data: job, error } = useQuery({
    queryKey: ["upload", jobId],
    queryFn: () => getJson<Job>(`/ingest/uploads/${jobId}`),
    enabled: jobId !== null,
    refetchInterval: (query) => (finished(query.state.data) ? false : 1000),
  });

  useEffect(() => {
    if (finished(job)) {
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      queryClient.invalidateQueries({ queryKey: ["kpis"] });
    }
  }, [job?.status]);

  const message = send.error?.message ?? error?.message;
  return (
    <section className="card">
      <label className="drop" onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => { e.preventDefault(); setFile(e.dataTransfer.files[0] ?? null); }}>
        <strong>{file ? file.name : "Drop a sales CSV here, or click to choose"}</strong>
        <small>Up to 5 MB and 100,000 rows</small>
        <input type="file" accept=".csv" aria-label="CSV file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      </label>
      <button className="primary" disabled={!file || send.isPending} onClick={() => file && send.mutate(file)}>Upload</button>
      {message && <p role="alert">{message}</p>}
      {job && (
        <p>
          <progress
            value={finished(job) ? 1 : job.loaded_rows + job.failed_rows}
            max={finished(job) ? 1 : job.total_rows || 1}
          />{" "}
          {job.status}: {job.loaded_rows} loaded, {job.failed_rows} failed
          {(job.failed_rows > 0 || job.status === "failed") && <button onClick={() => download(`/ingest/uploads/${jobId}/errors.csv`, `upload-${jobId}-errors.csv`)}>Error report</button>}
        </p>
      )}
    </section>
  );
}
