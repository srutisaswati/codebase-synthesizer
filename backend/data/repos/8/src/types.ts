export type UnderstandingLevel = 'Beginner' | 'Intermediate' | 'Expert';
export type ArchitectureType = 'Monolith' | 'Microservices' | 'MVC' | 'Layered';

export interface FileNode {
  name: string;
  type: 'file' | 'folder';
  children?: FileNode[];
  summary?: string;
  functions?: string[];
  dependencies?: string[];
}

export interface ProjectConfig {
  language: string;
  framework: string;
  architecture: ArchitectureType;
  level: UnderstandingLevel;
}

export interface AppState {
  view: 'landing' | 'upload' | 'processing' | 'dashboard' | 'settings';
  projectConfig: ProjectConfig;
  uploadedFiles: FileNode[];
  selectedFile: FileNode | null;
}
