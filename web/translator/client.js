export const MAX_LENGTH = 5000;

export class TranslationError extends Error {
  constructor(message, code = 'client_error', retryable = false) {
    super(message);
    this.code = code;
    this.retryable = retryable;
  }
}

export function validResponse(value) {
  return value && ['translation', 'model_id', 'model_version', 'notice']
    .every(key => typeof value[key] === 'string' && value[key].length > 0)
    && Number.isFinite(value.latency_ms) && value.latency_ms >= 0;
}

export function createClient({ baseUrl = '', mock = false, timeoutMs = 15000,
  fetchImpl = globalThis.fetch } = {}) {
  return async function translate(text) {
    if (typeof text !== 'string' || !text.trim() || text.length > MAX_LENGTH)
      throw new TranslationError('Enter between 1 and 5000 characters.');
    if (mock) {
      await new Promise(resolve => setTimeout(resolve, 200));
      return { translation: 'Illustrative mock output: ' + text,
        model_id: 'mock', model_version: 'development', latency_ms: 200,
        notice: 'Mock output; no translation was performed.' };
    }
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetchImpl(baseUrl.replace(/\/$/, '') + '/translate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }), signal: controller.signal,
      });
      const data = await response.json();
      if (!response.ok) {
        if (typeof data?.code === 'string' && typeof data.message === 'string'
          && typeof data.retryable === 'boolean')
          throw new TranslationError(data.message, data.code, data.retryable);
        throw new TranslationError('The service returned an error.', 'http_error', true);
      }
      if (!validResponse(data)) throw new TranslationError('Invalid service response.', 'invalid_response');
      return data;
    } catch (error) {
      if (error instanceof TranslationError) throw error;
      if (controller.signal.aborted) throw new TranslationError('Request timed out.', 'timeout', true);
      throw new TranslationError('Cannot reach the translation service.', 'network_error', true);
    } finally { clearTimeout(timer); }
  };
}
