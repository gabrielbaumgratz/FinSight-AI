import { streamSSE } from '@/lib/api'

function sseResponse(chunks: string[]): Response {
  const body = new ReadableStream({
    start(controller) {
      for (const c of chunks) controller.enqueue(new TextEncoder().encode(c))
      controller.close()
    },
  })
  return new Response(body, { status: 200, headers: { 'Content-Type': 'text/event-stream' } })
}

describe('streamSSE', () => {
  it('parses events split across network chunks', async () => {
    vi.stubGlobal('fetch', vi.fn(async () =>
      sseResponse(['event: meta\ndata: {"message_id":"m1"}\n\nevent: tok', 'en\ndata: {"text":"Revenue [S1]"}\n\n', 'event: done\ndata: {"grounding_status":"grounded"}\n\n']),
    ))
    const events = []
    for await (const e of streamSSE('/conversations/x/messages', { content: 'q' })) events.push(e)
    expect(events.map((e) => e.event)).toEqual(['meta', 'token', 'done'])
    expect(events[1].data.text).toBe('Revenue [S1]')
    vi.unstubAllGlobals()
  })
})
