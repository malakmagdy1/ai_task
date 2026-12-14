import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import App from './App';

// jsdom does not implement this browser scrolling API. Mock it in tests only.
const originalScrollIntoView = Element.prototype.scrollIntoView;

beforeAll(() => {
  Object.defineProperty(Element.prototype, 'scrollIntoView', {
    configurable: true,
    writable: true,
    value: vi.fn(),
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

afterAll(() => {
  if (originalScrollIntoView) {
    Object.defineProperty(Element.prototype, 'scrollIntoView', {
      configurable: true,
      writable: true,
      value: originalScrollIntoView,
    });
  } else {
    Reflect.deleteProperty(Element.prototype, 'scrollIntoView');
  }
});

function mockApi() {
  const calls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, options?: RequestInit) => {
    const path = new URL(url).pathname;
    const method = options?.method ?? 'GET';
    calls.push(`${method} ${path}`);
    const result = path === '/health' ? { status: 'ok' }
      : path === '/api/conversations' && method === 'POST' ? { id: 'new-chat' }
      : path === '/api/chat' ? { answer: 'Hello!', sources: [], conversation_id: 'new-chat' }
      : [];
    return { ok: true, json: async () => result };
  }));
  return calls;
}

describe('chat workspace UI', () => {
  it('shows attach button and theme toggle before a chat is created', async () => {
    mockApi();
    render(<App />);
    expect(screen.getByRole('button', { name: 'Attach PDF' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Toggle dark mode' })).toBeTruthy();
    expect(screen.getByRole('textbox', { name: 'Ask about your documents' })).toBeTruthy();
    // Wait for async initialization to settle before the test finishes.
    await waitFor(() => expect(screen.getByText('Connected')).toBeTruthy());
  });
});

describe('general chat composer', () => {
  it('sends a text message without requiring an attached PDF', async () => {
    const calls = mockApi();
    render(<App />);
    const composer = screen.getByRole('textbox', { name: 'Ask about your documents' });
    const send = screen.getByRole('button', { name: 'Send message' });
    expect(send).toHaveProperty('disabled', true);
    fireEvent.change(composer, { target: { value: 'Hi' } });
    expect(send).toHaveProperty('disabled', false);
    fireEvent.click(send);
    await waitFor(() => expect(screen.getByText('Hello!')).toBeTruthy());
    expect(calls).toContain('POST /api/conversations');
    expect(calls).toContain('POST /api/chat');
  });
});
