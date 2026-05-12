import { FileNode } from './types';

export const MOCK_FILE_TREE: FileNode[] = [
  {
    name: 'src',
    type: 'folder',
    children: [
      {
        name: 'components',
        type: 'folder',
        children: [
          {
            name: 'Auth.tsx',
            type: 'file',
            summary: 'Handles user authentication logic and JWT storage.',
            functions: ['login()', 'logout()', 'refreshSession()'],
            dependencies: ['axios', 'jwt-decode']
          },
          {
            name: 'Dashboard.tsx',
            type: 'file',
            summary: 'Main user interface for project overview.',
            functions: ['fetchStats()', 'renderCharts()'],
            dependencies: ['recharts', 'lucide-react']
          }
        ]
      },
      {
        name: 'services',
        type: 'folder',
        children: [
          {
            name: 'api.ts',
            type: 'file',
            summary: 'Centralized API client configuration.',
            functions: ['get()', 'post()', 'put()', 'del()'],
            dependencies: ['axios']
          }
        ]
      },
      {
        name: 'App.tsx',
        type: 'file',
        summary: 'Root component and routing configuration.',
        functions: ['App()'],
        dependencies: ['react-router-dom', 'motion']
      }
    ]
  },
  {
    name: 'package.json',
    type: 'file',
    summary: 'Project dependencies and scripts.',
    functions: [],
    dependencies: []
  }
];
