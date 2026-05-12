import { useEffect, useState } from 'react';
import { ChevronDown, FileText, Loader2, AlertCircle, FileCode2 } from 'lucide-react';
import { useProjectFiles } from '../hooks/useProjectFiles';
import { useFileExplanation } from '../hooks/useFileExplanation';

interface FileExplorerProps {
  projectId: number | null;
}

function getFileName(path: string): string {
  const parts = path.split('/');
  return parts[parts.length - 1] || path;
}

function getFileFolder(path: string): string {
  const index = path.lastIndexOf('/');
  return index >= 0 ? path.slice(0, index) : '';
}

export function FileExplorer({ projectId }: FileExplorerProps) {
  const { files, loading, error, refetch } = useProjectFiles(projectId);
  const {
    explanations,
    loadingFileId,
    errorByFileId,
    loadExplanation,
    clearError,
  } = useFileExplanation(projectId);
  const [openFileId, setOpenFileId] = useState<number | null>(null);

  useEffect(() => {
    setOpenFileId(null);
  }, [projectId]);

  const handleToggle = async (fileId: number) => {
    if (openFileId === fileId) {
      setOpenFileId(null);
      return;
    }

    setOpenFileId(fileId);
    await loadExplanation(fileId);
  };

  return (
    <section className="bg-bg-secondary rounded-3xl border border-border-subtle shadow-xl flex flex-col min-h-[320px]">
      <div className="p-5 border-b border-border-subtle bg-black/20 flex items-start justify-between gap-4">
        <div>
          <h2 className="text-sm font-bold flex items-center gap-3 uppercase tracking-widest">
            <FileCode2 size={18} className="text-accent-primary" />
            File Explorer
          </h2>
          <p className="mt-2 text-xs text-text-tertiary">
            {files.length > 0 ? `${files.length} indexed files` : 'Explore files from the indexed project.'}
          </p>
        </div>
        <button
          type="button"
          onClick={() => refetch()}
          className="text-[10px] font-bold uppercase tracking-widest text-text-tertiary hover:text-text-primary transition-colors"
        >
          Refresh
        </button>
      </div>

      <div className="flex-1 overflow-y-auto">
        {loading && (
          <div className="p-4 space-y-3 animate-pulse">
            {Array.from({ length: 4 }).map((_, index) => (
              <div key={index} className="rounded-2xl border border-border-subtle bg-black/20 p-4">
                <div className="h-4 w-44 rounded bg-white/10 mb-3" />
                <div className="h-3 w-32 rounded bg-white/5" />
              </div>
            ))}
          </div>
        )}

        {!loading && error && (
          <div className="p-5">
            <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">
              <div className="flex items-start gap-3">
                <AlertCircle size={16} className="mt-0.5 shrink-0" />
                <div className="flex-1">
                  <p className="font-medium">Failed to load file list.</p>
                  <p className="mt-1 text-red-200/90">{error.message}</p>
                  <button
                    type="button"
                    onClick={() => refetch()}
                    className="mt-3 text-xs font-bold uppercase tracking-widest underline underline-offset-4"
                  >
                    Retry
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {!loading && !error && files.length === 0 && (
          <div className="p-6 text-sm text-text-tertiary">
            <p className="font-medium text-text-secondary">No indexed files available yet.</p>
            <p className="mt-2">Index the project to explore files here.</p>
          </div>
        )}

        {!loading && !error && files.length > 0 && (
          <div className="divide-y divide-border-subtle/70">
            {files.map((file) => {
              const isOpen = openFileId === file.id;
              const explanation = explanations[file.id];
              const loadingThisFile = loadingFileId === file.id;
              const fileError = errorByFileId[file.id];
              const displayName = getFileName(file.path);
              const folderName = getFileFolder(file.path);

              return (
                <div key={file.id} className="px-4 py-3">
                  <button
                    type="button"
                    onClick={() => handleToggle(file.id)}
                    aria-expanded={isOpen}
                    className="w-full rounded-2xl border border-transparent px-3 py-3 text-left transition-all hover:border-border-subtle hover:bg-black/20 focus:outline-none focus:ring-2 focus:ring-accent-primary/40"
                  >
                    <div className="flex items-start justify-between gap-4">
                      <div className="min-w-0 flex items-start gap-3">
                        <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-accent-primary/10 text-accent-primary">
                          <FileText size={16} />
                        </div>
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="truncate text-sm font-semibold text-text-primary">{displayName}</span>
                            <span className="rounded-full border border-accent-primary/20 bg-accent-primary/10 px-2 py-0.5 text-[10px] font-bold uppercase tracking-widest text-accent-primary">
                              {file.language}
                            </span>
                          </div>
                          <p className="mt-1 truncate text-xs text-text-tertiary">{folderName || file.path}</p>
                        </div>
                      </div>
                      <ChevronDown
                        size={16}
                        className={`mt-1 shrink-0 text-text-tertiary transition-transform ${isOpen ? 'rotate-180 text-accent-primary' : ''}`}
                      />
                    </div>
                  </button>

                  {isOpen && (
                    <div className="mt-3 rounded-2xl border border-border-subtle bg-black/20 p-4 text-sm text-text-secondary">
                      {loadingThisFile && (
                        <div className="flex items-center gap-3 text-text-tertiary">
                          <Loader2 size={16} className="animate-spin text-accent-primary" />
                          Loading file explanation...
                        </div>
                      )}

                      {!loadingThisFile && fileError && (
                        <div className="text-red-300">
                          <p className="font-medium">Could not load the file explanation.</p>
                          <p className="mt-1 text-red-200/90">{fileError.message}</p>
                          <button
                            type="button"
                            onClick={async () => {
                              clearError(file.id);
                              await loadExplanation(file.id);
                            }}
                            className="mt-3 text-xs font-bold uppercase tracking-widest underline underline-offset-4"
                          >
                            Retry
                          </button>
                        </div>
                      )}

                      {!loadingThisFile && !fileError && explanation && explanation.available && (
                        <div className="space-y-3">
                          <div className="flex items-center justify-between gap-3">
                            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-text-tertiary">
                              {explanation.cached ? 'Cached explanation' : 'Generated explanation'}
                            </p>
                            <span className="rounded-full border border-border-subtle bg-black/20 px-2 py-0.5 text-[10px] font-bold uppercase tracking-widest text-text-tertiary">
                              {explanation.language}
                            </span>
                          </div>
                          <p className="whitespace-pre-wrap leading-relaxed">{explanation.explanation}</p>
                        </div>
                      )}

                      {!loadingThisFile && !fileError && explanation && !explanation.available && (
                        <p className="text-text-tertiary">No explanation available yet for this file.</p>
                      )}

                      {!loadingThisFile && !fileError && !explanation && (
                        <p className="text-text-tertiary">No explanation available yet for this file.</p>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}