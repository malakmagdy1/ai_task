import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, cleanup } from '@testing-library/react';
import App from './App';

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
describe('chat UI', () => {
  it('shows empty welcome and upload control', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: true, json: async () => url.endsWith('/api/documents') ? [] : [] })));
    render(<App />);
    expect(screen.getByText(/Knowledge at your/i)).toBeTruthy();
    expect(screen.getByText(/Upload a PDF/i)).toBeTruthy();
    expect(screen.getByRole('textbox', {name:/Ask about your documents/i}).hasAttribute('disabled')).toBe(true);
  });
});
