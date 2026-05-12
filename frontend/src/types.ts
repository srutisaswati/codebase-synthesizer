export type UnderstandingLevel = 'Beginner' | 'Intermediate' | 'Expert';
export type ArchitectureType = 'Monolith' | 'Microservices' | 'MVC' | 'Layered';

export interface ProjectConfig {
  language: string;
  framework: string;
  architecture: ArchitectureType;
  level: UnderstandingLevel;
}
