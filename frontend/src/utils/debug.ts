import { config } from '../config';

export function logDevError(message: string, error: unknown): void {
  if (config.isDev) {
    console.error(message, error);
  }
}