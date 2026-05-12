import React, { useState, useEffect } from 'react';
import { 
  Upload, 
  Settings, 
  LayoutDashboard, 
  FileCode, 
  MessageSquare, 
  Send, 
  Search, 
  Code2, 
  Cpu, 
  Info,
  ArrowRight,
  Loader2,
  CheckCircle2,
  AlertCircle
} from 'lucide-react';
import { motion, AnimatePresence } from 'motion/react';
import { ProjectConfig, UnderstandingLevel, ArchitectureType } from './types';
import { useProjects } from './hooks/useProjects';
import { useProject } from './hooks/useProject';
import { useProjectChat } from './hooks/useProjectChat';
import { useProjectDocs } from './hooks/useProjectDocs';
import { FileExplorer } from './components/FileExplorer';
import { ChatRequest, CreateProjectRequest } from './api/types';
import { NormalizedError } from './utils/apiError';
import { logDevError } from './utils/debug';

export default function App() {
  // View state
  const [view, setView] = useState<'landing' | 'upload' | 'processing' | 'dashboard' | 'settings'>('landing');
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);
  const [uiError, setUiError] = useState<NormalizedError | null>(null);
  const [lastChatRequest, setLastChatRequest] = useState<ChatRequest | null>(null);

  // Config
  const [projectConfig, setProjectConfig] = useState<ProjectConfig>({
    language: 'TypeScript',
    framework: 'React',
    architecture: 'Layered',
    level: 'Intermediate'
  });

  // Processing state for animations
  const [processingStep, setProcessingStep] = useState(0);
  const processingSteps = ["Parsing files...", "Generating embeddings...", "Building index..."];

  // Chat input
  const [chatInput, setChatInput] = useState('');

  // API hooks
  const activeProjectId = selectedProjectId;
  const projects = useProjects(view === 'landing' || view === 'dashboard');
  const project = useProject(activeProjectId);
  const chat = useProjectChat(activeProjectId);
  const docs = useProjectDocs(activeProjectId);

  // For file upload
  const fileInputRef = React.useRef<HTMLInputElement>(null);

  const createPayload = (): CreateProjectRequest => ({
    name: `project-${Date.now()}`,
    description: `Analysis of ${projectConfig.language} ${projectConfig.framework} project`,
    user_selected_language: projectConfig.language,
    user_selected_framework: projectConfig.framework,
    user_selected_architecture: projectConfig.architecture,
  });

  // Handle file upload
  const handleFileUpload = async (file: File) => {
    setUiError(null);

    if (!selectedProjectId) {
      setUiError({ message: 'Please create or select a project before uploading.' });
      return;
    }

    if (!file.name.endsWith('.zip')) {
      setUiError({ message: 'Please select a .zip file.' });
      return;
    }

    try {
      await project.upload(file);
      // After upload, trigger indexing
      setProcessingStep(0);
      setView('processing');
      
      // Start indexing
      setTimeout(async () => {
        try {
          await project.reindex();
          // After indexing, load data and go to dashboard
          setTimeout(() => {
            setView('dashboard');
          }, 1000);
        } catch (error) {
          logDevError('Failed to index:', error);
          setUiError({ message: 'Indexing failed. You can retry indexing from the dashboard.' });
          setView('dashboard');
        }
      }, 500);
    } catch (error) {
      logDevError('Failed to upload:', error);
      setUiError({ message: 'Upload failed. Please verify the ZIP and try again.' });
    }
  };

  // Handle chat message
  const handleSendMessage = async () => {
    if (!chatInput.trim() || !selectedProjectId) return;
    
    const question = chatInput;
    setChatInput('');

    const request: ChatRequest = {
      question,
      top_k: 8,
    };
    setLastChatRequest(request);

    await chat.sendQuestion(request);
  };

  const handleRetryChat = async () => {
    if (!lastChatRequest) return;
    await chat.sendQuestion(lastChatRequest);
  };

  // Simulate processing animation
  useEffect(() => {
    if (view === 'processing') {
      const timer = setInterval(() => {
        setProcessingStep(prev => {
          if (prev >= processingSteps.length - 1) {
            clearInterval(timer);
            return prev;
          }
          return prev + 1;
        });
      }, 1500);
      return () => clearInterval(timer);
    }
  }, [view]);

  // Render functions
  const renderLanding = () => {
    if (projects.loading) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-bg-primary">
          <Loader2 className="animate-spin text-accent-primary" size={40} />
        </div>
      );
    }

    return (
      <div className="min-h-screen flex flex-col items-center justify-center p-6 text-center bg-bg-primary relative">
        <motion.div 
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="max-w-4xl"
        >
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-accent-primary/10 text-accent-primary text-xs font-bold mb-8 border border-accent-primary/20 uppercase tracking-widest">
            <Cpu size={14} />
            <span>Next-Gen Code Intelligence</span>
          </div>
          <h1 className="text-7xl md:text-9xl font-bold tracking-tighter text-text-primary mb-8 leading-[0.85]">
            Understand Any <br />
            <span className="text-accent-primary">Codebase</span>
          </h1>
          <p className="text-xl md:text-2xl text-text-secondary mb-12 leading-relaxed max-w-2xl mx-auto">
            Programmatically spin up isolated analysis for instant code execution in your AI agents and code playgrounds.
          </p>

          {projects.error && (
            <div className="mb-8 p-4 bg-red-500/10 border border-red-500/30 rounded-lg text-red-400 text-sm">
              <AlertCircle className="inline mr-2" size={16} />
              {projects.error.message}
              <button
                onClick={() => projects.refetch()}
                className="ml-3 underline text-red-300 hover:text-red-200"
              >
                Retry
              </button>
            </div>
          )}

          {uiError && (
            <div className="mb-8 p-4 bg-red-500/10 border border-red-500/30 rounded-lg text-red-400 text-sm">
              <AlertCircle className="inline mr-2" size={16} />
              {uiError.message}
            </div>
          )}

          <div className="flex flex-col sm:flex-row gap-6 justify-center items-center">
            <button 
              onClick={async () => {
                setUiError(null);
                try {
                  const newProject = await projects.createProject(createPayload());
                  setSelectedProjectId(newProject.id);
                  setView('upload');
                } catch (error) {
                  logDevError('Failed to create project from landing:', error);
                }
              }}
              disabled={projects.creating}
              className="btn-primary"
            >
              {projects.creating ? 'Creating...' : 'New Project'}
            </button>
            <button 
              onClick={() => {
                if (projects.projects.length > 0) {
                  setSelectedProjectId(projects.projects[0].id);
                  setView('dashboard');
                }
              }}
              disabled={projects.projects.length === 0}
              className="text-text-primary font-bold flex items-center gap-2 hover:text-accent-primary transition-colors group disabled:opacity-50"
            >
              View Recent <ArrowRight size={20} className="group-hover:translate-x-1 transition-transform" />
            </button>
          </div>

          {projects.projects.length > 0 && (
            <div className="mt-16">
              <p className="text-text-tertiary mb-6 uppercase text-xs font-bold tracking-widest">Recent Projects</p>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 max-w-3xl mx-auto">
                {projects.projects.slice(0, 3).map(p => (
                  <button
                    key={p.id}
                    onClick={() => {
                      setSelectedProjectId(p.id);
                      setView('dashboard');
                    }}
                    className="p-4 bg-bg-secondary border border-border-subtle rounded-xl hover:border-accent-primary/50 transition-all text-left"
                  >
                    <p className="font-bold text-sm truncate">{p.name}</p>
                    <p className="text-[10px] text-text-tertiary mt-2">
                      {p.total_files} files • {p.total_chunks} chunks
                    </p>
                    <div className="flex items-center gap-2 mt-3">
                      <div className={`w-2 h-2 rounded-full ${p.status === 'indexed' ? 'bg-accent-primary' : 'bg-accent-blue'}`}></div>
                      <span className="text-[10px] font-bold uppercase tracking-wider text-text-tertiary">
                        {p.status}
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </motion.div>
      </div>
    );
  };

  const renderUpload = () => (
    <div className="min-h-screen bg-bg-primary p-6 md:p-12">
      <div className="max-w-5xl mx-auto">
        <button 
          onClick={() => setView('landing')}
          className="mb-12 text-text-tertiary hover:text-text-primary flex items-center gap-2 transition-colors uppercase text-xs font-bold tracking-widest"
        >
          <ArrowRight className="rotate-180" size={18} />
          Back to home
        </button>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-12">
          <div className="lg:col-span-2 space-y-8">
            <section className="bg-bg-secondary p-10 rounded-3xl border border-border-subtle shadow-2xl">
              <h2 className="text-2xl font-bold mb-8 flex items-center gap-3">
                <Upload size={24} className="text-accent-primary" />
                Upload Project
              </h2>

              {project.error && (
                <div className="mb-6 p-4 bg-red-500/10 border border-red-500/30 rounded-lg text-red-400 text-sm">
                  <AlertCircle className="inline mr-2" size={16} />
                  {project.error.message}
                </div>
              )}

              {uiError && (
                <div className="mb-6 p-4 bg-red-500/10 border border-red-500/30 rounded-lg text-red-400 text-sm">
                  <AlertCircle className="inline mr-2" size={16} />
                  {uiError.message}
                </div>
              )}

              <div 
                className="border-2 border-dashed border-border-subtle rounded-2xl p-16 flex flex-col items-center justify-center text-center hover:border-accent-primary/50 transition-all cursor-pointer bg-black/20 group"
                onClick={() => fileInputRef.current?.click()}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".zip"
                  style={{ display: 'none' }}
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) handleFileUpload(file);
                  }}
                  disabled={project.uploading}
                />

                <div className="w-20 h-20 bg-accent-primary/10 rounded-full flex items-center justify-center mb-6 group-hover:scale-110 transition-transform">
                  {project.uploading ? (
                    <Loader2 className="text-accent-primary animate-spin" size={36} />
                  ) : (
                    <Upload size={36} className="text-accent-primary" />
                  )}
                </div>
                <p className="text-xl font-bold text-text-primary mb-2">
                  {project.uploading ? 'Uploading...' : 'Drag and drop ZIP or click to select'}
                </p>
                <p className="text-text-tertiary">Maximum size: 500MB</p>
                <button 
                  className="mt-8 px-8 py-3 bg-white/5 border border-border-strong rounded-xl text-sm font-bold hover:bg-white/10 transition-colors disabled:opacity-50"
                  disabled={project.uploading}
                >
                  {project.uploading ? 'Uploading...' : 'Select Files'}
                </button>
              </div>
            </section>
          </div>

          <div className="space-y-8">
            <section className="bg-bg-secondary p-8 rounded-3xl border border-border-subtle shadow-xl">
              <h2 className="text-xl font-bold mb-6 flex items-center gap-3">
                <Settings size={20} className="text-accent-primary" />
                Configuration
              </h2>
              <div className="space-y-6">
                <div>
                  <label className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] block mb-2">Language</label>
                  <select 
                    className="w-full p-3.5 bg-black/40 border border-border-strong rounded-xl text-sm outline-none focus:border-accent-primary/50 transition-colors appearance-none"
                    value={projectConfig.language}
                    onChange={(e) => setProjectConfig(s => ({ ...s, language: e.target.value }))}
                  >
                    <option>TypeScript</option>
                    <option>JavaScript</option>
                    <option>Python</option>
                    <option>Go</option>
                  </select>
                </div>
                <div>
                  <label className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] block mb-2">Framework</label>
                  <select 
                    className="w-full p-3.5 bg-black/40 border border-border-strong rounded-xl text-sm outline-none focus:border-accent-primary/50 transition-colors appearance-none"
                    value={projectConfig.framework}
                    onChange={(e) => setProjectConfig(s => ({ ...s, framework: e.target.value }))}
                  >
                    <option>React</option>
                    <option>Django</option>
                    <option>Node.js</option>
                    <option>Vue</option>
                  </select>
                </div>
                <div>
                  <label className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] block mb-2">Architecture</label>
                  <select 
                    className="w-full p-3.5 bg-black/40 border border-border-strong rounded-xl text-sm outline-none focus:border-accent-primary/50 transition-colors appearance-none"
                    value={projectConfig.architecture}
                    onChange={(e) => setProjectConfig(s => ({ ...s, architecture: e.target.value as ArchitectureType }))}
                  >
                    <option>Layered</option>
                    <option>Monolith</option>
                    <option>Microservices</option>
                    <option>MVC</option>
                  </select>
                </div>
                <div>
                  <label className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] block mb-2">Understanding Level</label>
                  <div className="grid grid-cols-3 gap-2">
                    {(['Beginner', 'Intermediate', 'Expert'] as UnderstandingLevel[]).map(lvl => (
                      <button
                        key={lvl}
                        onClick={() => setProjectConfig(s => ({ ...s, level: lvl }))}
                        className={`py-2.5 text-[10px] font-bold rounded-lg border transition-all uppercase tracking-wider ${
                          projectConfig.level === lvl 
                            ? 'bg-accent-primary text-text-inverse border-accent-primary' 
                            : 'bg-transparent text-text-tertiary border-border-strong hover:border-border-strong'
                        }`}
                      >
                        {lvl}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </section>
          </div>
        </div>
      </div>
    </div>
  );

  const renderProcessing = () => (
    <div className="min-h-screen flex flex-col items-center justify-center p-6 bg-bg-primary">
      <div className="w-full max-w-md text-center">
        <div className="relative w-28 h-28 mx-auto mb-10">
          <div className="absolute inset-0 border-4 border-border-subtle rounded-full"></div>
          <motion.div 
            className="absolute inset-0 border-4 border-accent-primary rounded-full border-t-transparent"
            animate={{ rotate: 360 }}
            transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
          ></motion.div>
          <div className="absolute inset-0 flex items-center justify-center">
            <Cpu className="text-accent-primary" size={40} />
          </div>
        </div>
        <h2 className="text-3xl font-bold text-text-primary mb-3">Analyzing Codebase</h2>
        <p className="text-text-tertiary mb-12">Building your intelligent code playground...</p>
        
        <div className="space-y-4">
          {processingSteps.map((step, i) => (
            <div key={i} className="flex items-center gap-4 text-left p-4 rounded-2xl bg-bg-secondary border border-border-subtle shadow-lg">
              {processingStep > i ? (
                <CheckCircle2 className="text-accent-primary" size={22} />
              ) : processingStep === i ? (
                <Loader2 className="text-accent-primary animate-spin" size={22} />
              ) : (
                <div className="w-5 h-5 rounded-full border-2 border-border-strong"></div>
              )}
              <span className={`text-sm font-bold uppercase tracking-widest ${processingStep === i ? 'text-text-primary' : 'text-text-tertiary'}`}>
                {step}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );

  const renderDashboard = () => {
    if (!selectedProjectId) return null;
    if (project.loading) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-bg-primary">
          <Loader2 className="animate-spin text-accent-primary" size={40} />
        </div>
      );
    }

    if (project.error) {
      return (
        <div className="min-h-screen flex flex-col items-center justify-center bg-bg-primary p-6">
          <AlertCircle className="text-red-500 mb-4" size={48} />
          <p className="text-red-400 font-bold mb-4">{project.error.message}</p>
          <div className="flex gap-3">
            <button
              onClick={() => project.refetch()}
              className="btn-primary"
            >
              Retry
            </button>
            <button
              onClick={() => setView('landing')}
              className="btn-primary"
            >
              Back to Home
            </button>
          </div>
        </div>
      );
    }

    if (!project.project) {
      return (
        <div className="min-h-screen flex flex-col items-center justify-center bg-bg-primary">
          <p className="text-text-tertiary">Project not found</p>
          <button
            onClick={() => setView('landing')}
            className="btn-primary mt-4"
          >
            Back to Home
          </button>
        </div>
      );
    }

    const detectionConfidence = project.project.detection_confidence ?? 0;
    const isIndexed = project.project.status === 'indexed';
    const hasStrongDetection = isIndexed && detectionConfidence >= 0.55;

    const languageValue = hasStrongDetection
      ? (project.project.detected_primary_language || 'Unknown')
      : (project.project.user_selected_language || project.project.detected_primary_language || 'Unknown');

    const frameworkValue = hasStrongDetection
      ? (project.project.detected_framework || 'Unknown')
      : (project.project.user_selected_framework || project.project.detected_framework || 'Unknown');

    const architectureValue = hasStrongDetection
      ? (project.project.detected_architecture || 'Unknown architecture')
      : (project.project.user_selected_architecture || project.project.detected_architecture || 'Unknown architecture');

    const architectureText = isIndexed
      ? hasStrongDetection
        ? `Repository analysis indicates a ${architectureValue.toLowerCase()} structure built around ${frameworkValue}.`
        : `Repository signals are mixed or limited, so architecture detection is uncertain. Current best guess is ${architectureValue.toLowerCase()}.`
      : 'Detection runs during indexing. The selected values are shown as initial hints until repository analysis completes.';

    return (
      <div className="h-screen flex bg-bg-primary overflow-hidden">
        {/* Sidebar */}
        <aside className="w-72 bg-bg-primary border-r border-border-subtle flex flex-col">
          <div className="p-8 flex items-center gap-3">
            <div className="w-10 h-10 bg-accent-primary rounded-xl flex items-center justify-center shadow-[0_0_20px_rgba(212,255,89,0.2)]">
              <Code2 className="text-text-inverse" size={22} />
            </div>
            <span className="font-bold text-xl tracking-tighter text-text-primary">CodeLens AI</span>
          </div>
          
          <nav className="flex-1 px-4 space-y-2">
            <button className="w-full flex items-center gap-3 px-4 py-3 text-sm font-bold text-text-inverse bg-accent-primary rounded-xl transition-all">
              <LayoutDashboard size={20} />
              Dashboard
            </button>
            <button 
              onClick={() => setView('upload')}
              className="w-full flex items-center gap-3 px-4 py-3 text-sm font-bold text-text-tertiary hover:text-text-primary hover:bg-white/5 rounded-xl transition-all"
            >
              <Upload size={20} />
              New Project
            </button>
            <button 
              onClick={() => setView('settings')}
              className="w-full flex items-center gap-3 px-4 py-3 text-sm font-bold text-text-tertiary hover:text-text-primary hover:bg-white/5 rounded-xl transition-all"
            >
              <Settings size={20} />
              Settings
            </button>
          </nav>

          <div className="p-6">
            <div className="p-5 bg-bg-secondary rounded-2xl border border-border-subtle">
              <p className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] mb-3">Active Project</p>
              <p className="text-sm font-bold text-text-primary truncate mb-3">{project.project.name}</p>
              <div className="flex items-center gap-2">
                <span className={`w-2 h-2 rounded-full ${project.project.status === 'indexed' ? 'bg-accent-primary animate-pulse' : 'bg-accent-blue'}`}></span>
                <span className="text-[10px] font-bold text-accent-blue uppercase tracking-wider">{project.project.status}</span>
              </div>
            </div>
          </div>
        </aside>

        {/* Main Content */}
        <main className="flex-1 flex flex-col overflow-hidden">
          {/* Header */}
          <header className="h-20 bg-bg-primary border-b border-border-subtle px-8 flex items-center justify-between">
            <div className="flex items-center gap-6">
              <div className="flex items-center gap-3 px-4 py-2 bg-bg-secondary rounded-xl border border-border-subtle">
                <Search size={18} className="text-text-tertiary" />
                <input type="text" placeholder="Search files..." className="bg-transparent text-sm font-medium outline-none w-64 text-text-primary placeholder:text-text-tertiary" />
              </div>
            </div>
            <div className="flex items-center gap-4">
              <div className="text-right">
                <p className="text-sm font-bold text-text-primary">Files: {project.project.total_files}</p>
                <p className="text-[10px] font-bold text-accent-blue uppercase tracking-widest">Chunks: {project.project.total_chunks}</p>
              </div>
              <div className="w-10 h-10 rounded-xl bg-bg-secondary border border-border-strong flex items-center justify-center text-accent-blue font-bold text-sm">
                {project.project.total_files}
              </div>
            </div>
          </header>

          {/* Dashboard Grid */}
          <div className="flex-1 overflow-y-auto p-8">
            <div className="max-w-7xl mx-auto grid grid-cols-12 gap-8">
              
              {/* Summary Panel */}
              <div className="col-span-12 lg:col-span-7 space-y-8">
                <section className="bg-bg-secondary p-8 rounded-3xl border border-border-subtle shadow-xl">
                  <div className="flex items-center justify-between mb-8">
                    <h2 className="text-xl font-bold flex items-center gap-3">
                      <Info size={22} className="text-accent-primary" />
                      Project Summary
                    </h2>
                    <span className="px-3 py-1 bg-accent-primary/10 text-accent-primary text-[10px] font-bold rounded-lg border border-accent-primary/20 uppercase tracking-widest">
                      {projectConfig.level} Mode
                    </span>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-10">
                    <div className="space-y-6">
                      <div>
                        <h3 className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] mb-2">Architecture</h3>
                        <p className="text-sm text-text-secondary leading-relaxed">
                          {architectureText}
                        </p>
                      </div>
                      <div>
                        <h3 className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] mb-3">Project Info</h3>
                        <div className="flex flex-wrap gap-2">
                          <span className="px-3 py-1.5 bg-black/40 text-text-secondary text-[10px] font-bold rounded-lg border border-border-subtle uppercase tracking-wider">Status: {project.project.status}</span>
                          <span className="px-3 py-1.5 bg-black/40 text-text-secondary text-[10px] font-bold rounded-lg border border-border-subtle uppercase tracking-wider">Files: {project.project.total_files}</span>
                          <span className="px-3 py-1.5 bg-black/40 text-text-secondary text-[10px] font-bold rounded-lg border border-border-subtle uppercase tracking-wider">Chunks: {project.project.total_chunks}</span>
                          {isIndexed && (
                            <span className="px-3 py-1.5 bg-black/40 text-text-secondary text-[10px] font-bold rounded-lg border border-border-subtle uppercase tracking-wider">
                              Detection: {Math.round(detectionConfidence * 100)}%
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                    <div className="bg-black/20 p-6 rounded-2xl border border-border-subtle">
                      <h3 className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] mb-4">Tech Stack</h3>
                      <div className="space-y-4">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-text-tertiary uppercase tracking-wider">Language</span>
                          <span className="text-xs font-bold text-text-primary">{languageValue}</span>
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-text-tertiary uppercase tracking-wider">Framework</span>
                          <span className="text-xs font-bold text-text-primary">{frameworkValue}</span>
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-text-tertiary uppercase tracking-wider">Total Files</span>
                          <span className="text-xs font-bold text-accent-primary">{project.project.total_files}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </section>

                {/* Docs Section */}
                <AnimatePresence>
                  <motion.section
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="bg-bg-secondary p-8 rounded-3xl border border-border-subtle shadow-xl"
                  >
                    <h2 className="text-xl font-bold mb-6 flex items-center gap-3">
                      <FileCode size={22} className="text-accent-primary" />
                      Documentation
                    </h2>
                    {docs.loading && (
                      <div className="flex items-center gap-3 text-sm text-text-tertiary">
                        <Loader2 className="animate-spin text-accent-primary" size={18} />
                        Loading summaries...
                      </div>
                    )}
                    {!docs.loading && docs.error && (
                      <div className="p-4 bg-red-500/10 border border-red-500/30 rounded-lg text-red-400 text-sm">
                        <AlertCircle className="inline mr-2" size={16} />
                        {docs.error.message}
                        <button
                          onClick={() => docs.refetch()}
                          className="ml-3 underline text-red-300 hover:text-red-200"
                        >
                          Retry
                        </button>
                      </div>
                    )}
                    {!docs.loading && !docs.error && docs.summaries.length === 0 && (
                      <p className="text-sm text-text-tertiary">No summaries available yet. Run indexing to generate documentation.</p>
                    )}
                    {!docs.loading && !docs.error && docs.summaries.length > 0 && (
                      <div className="space-y-4">
                        {docs.summaries.map(summary => (
                          <div key={summary.id} className="p-4 bg-black/20 rounded-xl border border-border-subtle">
                            <h3 className="font-bold text-sm mb-2">{summary.title}</h3>
                            <p className="text-sm text-text-secondary line-clamp-2">{summary.summary}</p>
                            <span className="inline-block mt-3 px-2 py-1 text-[10px] bg-accent-primary/10 text-accent-primary rounded font-bold uppercase tracking-wider">
                              {summary.type}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </motion.section>
                </AnimatePresence>
              </div>

              {/* Sidebar Right: Chat */}
              <div className="col-span-12 lg:col-span-5 space-y-8">
                {/* Chat Interface */}
                <section className="bg-bg-secondary rounded-3xl border border-border-subtle shadow-xl flex flex-col h-[450px]">
                  <div className="p-5 border-b border-border-subtle bg-black/20">
                    <h2 className="text-sm font-bold flex items-center gap-3 uppercase tracking-widest">
                      <MessageSquare size={18} className="text-accent-primary" />
                      AI Assistant
                    </h2>
                  </div>

                  {project.project.status !== 'indexed' && (
                    <div className="flex-1 flex items-center justify-center text-center p-6">
                      <div>
                        <AlertCircle className="text-text-tertiary mx-auto mb-4" size={32} />
                        <p className="text-text-tertiary text-sm font-bold">
                          Project needs to be indexed before chat is available.
                        </p>
                        <button
                          onClick={async () => {
                            setUiError(null);
                            try {
                              await project.reindex();
                            } catch (error) {
                              logDevError('Manual reindex failed:', error);
                              setUiError({ message: 'Indexing failed. Please check backend logs and retry.' });
                            }
                          }}
                          disabled={project.indexing}
                          className="mt-4 px-4 py-2 bg-accent-primary text-text-inverse rounded font-bold text-xs uppercase tracking-wider disabled:opacity-50"
                        >
                          {project.indexing ? 'Indexing...' : 'Start Indexing'}
                        </button>
                        {uiError && <p className="mt-3 text-xs text-red-400">{uiError.message}</p>}
                      </div>
                    </div>
                  )}

                  {project.project.status === 'indexed' && (
                    <>
                      <div className="flex-1 overflow-y-auto p-6 space-y-5">
                        {chat.messages.length === 0 && (
                          <div className="h-full flex items-center justify-center text-center">
                            <p className="text-text-tertiary text-sm">Ask a question about the codebase...</p>
                          </div>
                        )}
                        {chat.messages.map((msg, i) => (
                          <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                            <div className={`max-w-[90%] p-4 rounded-2xl text-sm font-medium leading-relaxed ${
                              msg.role === 'user' 
                                ? 'bg-accent-primary text-text-inverse rounded-tr-none' 
                                : 'bg-black/40 text-text-secondary border border-border-subtle rounded-tl-none'
                            }`}>
                              {msg.content}
                              {msg.citations && msg.citations.length > 0 && (
                                <div className="mt-3 pt-3 border-t border-border-subtle text-[10px] space-y-1">
                                  <p className="font-bold text-text-tertiary">Citations:</p>
                                  {msg.citations.map((c, j) => (
                                    <div key={j} className="text-text-tertiary">
                                      {c.file_path} ({c.start_line}-{c.end_line})
                                    </div>
                                  ))}
                                </div>
                              )}
                            </div>
                          </div>
                        ))}
                        {chat.loading && (
                          <div className="flex justify-start">
                            <div className="p-4 rounded-2xl bg-black/40 border border-border-subtle">
                              <Loader2 className="text-accent-primary animate-spin" size={20} />
                            </div>
                          </div>
                        )}
                      </div>
                      <div className="p-5 border-t border-border-subtle">
                        {chat.error && (
                          <div className="mb-3 text-xs text-red-400 flex items-center justify-between gap-3">
                            <span>{chat.error.message}</span>
                            <button
                              onClick={handleRetryChat}
                              disabled={!lastChatRequest || chat.loading}
                              className="underline disabled:opacity-50"
                            >
                              Retry
                            </button>
                          </div>
                        )}
                        <div className="relative">
                          <input 
                            type="text" 
                            placeholder="Ask about the code..."
                            value={chatInput}
                            onChange={(e) => setChatInput(e.target.value)}
                            onKeyPress={(e) => e.key === 'Enter' && !chat.loading && handleSendMessage()}
                            disabled={chat.loading}
                            className="w-full pl-5 pr-14 py-4 bg-black/40 border border-border-strong rounded-2xl text-sm font-medium outline-none focus:border-accent-primary/50 transition-all text-text-primary placeholder:text-text-tertiary disabled:opacity-50"
                          />
                          <button 
                            onClick={handleSendMessage}
                            disabled={chat.loading || !chatInput.trim()}
                            className="absolute right-2.5 top-1/2 -translate-y-1/2 w-10 h-10 bg-accent-primary text-text-inverse rounded-xl flex items-center justify-center hover:bg-accent-hover transition-all shadow-[0_0_15px_rgba(212,255,89,0.3)] disabled:opacity-50"
                          >
                            <Send size={18} />
                          </button>
                        </div>
                      </div>
                    </>
                  )}
                </section>

                <FileExplorer projectId={selectedProjectId} />
              </div>
            </div>
          </div>
        </main>
      </div>
    );
  };

  const renderSettings = () => (
    <div className="min-h-screen bg-bg-primary p-6 md:p-12">
      <div className="max-w-2xl mx-auto">
        <button 
          onClick={() => setView('dashboard')}
          className="mb-12 text-text-tertiary hover:text-text-primary flex items-center gap-2 transition-colors uppercase text-xs font-bold tracking-widest"
        >
          <ArrowRight className="rotate-180" size={18} />
          Back to dashboard
        </button>

        <section className="bg-bg-secondary p-10 rounded-3xl border border-border-subtle shadow-2xl">
          <h2 className="text-3xl font-bold mb-10 flex items-center gap-4">
            <Settings size={32} className="text-accent-primary" />
            User Settings
          </h2>
          
          <div className="space-y-10">
            <div>
              <h3 className="text-xs font-bold text-text-tertiary uppercase tracking-[0.2em] mb-6">Analysis Preferences</h3>
              <div className="space-y-6">
                <div>
                  <label className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] block mb-4">Default Understanding Level</label>
                  <div className="grid grid-cols-3 gap-3">
                    {(['Beginner', 'Intermediate', 'Expert'] as UnderstandingLevel[]).map(lvl => (
                      <button
                        key={lvl}
                        onClick={() => setProjectConfig(s => ({ ...s, level: lvl }))}
                        className={`py-4 text-xs font-bold rounded-xl border transition-all uppercase tracking-widest ${
                          projectConfig.level === lvl 
                            ? 'bg-accent-primary text-text-inverse border-accent-primary shadow-[0_0_20px_rgba(212,255,89,0.2)]' 
                            : 'bg-transparent text-text-tertiary border-border-strong hover:border-border-strong'
                        }`}
                      >
                        {lvl}
                      </button>
                    ))}
                  </div>
                  <p className="mt-4 text-[10px] font-bold text-text-tertiary uppercase tracking-wider">This affects how the AI explains code logic and architecture.</p>
                </div>
              </div>
            </div>

            <div className="pt-10 border-t border-border-subtle">
              <h3 className="text-xs font-bold text-text-tertiary uppercase tracking-[0.2em] mb-6">About</h3>
              <div className="p-6 bg-black/20 rounded-2xl border border-border-subtle">
                <p className="text-sm text-text-secondary">
                  CodeLens AI is powered by advanced code parsing, embedding, and grounded LLM responses via a FastAPI backend running Tree-sitter, BGE-M3 embeddings, and Qwen inference.
                </p>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  );

  return (
    <div className="font-sans text-text-primary">
      {view === 'landing' && renderLanding()}
      {view === 'upload' && renderUpload()}
      {view === 'processing' && renderProcessing()}
      {view === 'dashboard' && renderDashboard()}
      {view === 'settings' && renderSettings()}
    </div>
  );
}
