import type { Lang } from '@/lib/i18n'

export interface TourStep {
  /** Valor do atributo data-tour do elemento destacado. Sem alvo = cartão central. */
  target?: string
  placement?: 'right' | 'bottom' | 'left' | 'top'
  title: string
  body: string
  /** Pontos curtos opcionais exibidos como lista. */
  points?: string[]
  cta?: { label: string; to: string }
}

type Texts = { title: string; body: string; points?: string[]; cta?: string }
type Def = { target?: string; placement?: TourStep['placement']; to?: string } & Record<Lang, Texts>

const DEFS: Def[] = [
  {
    en: {
      title: 'Welcome to FinSight',
      body: 'FinSight answers questions about your financial reports and shows the exact page and excerpt behind every answer. This one-minute tour explains how it works.',
    },
    pt: {
      title: 'Bem-vindo ao FinSight',
      body: 'O FinSight responde perguntas sobre os seus relatórios financeiros e mostra a página e o trecho exatos por trás de cada resposta. Este tour de um minuto explica como ele funciona.',
    },
    es: {
      title: 'Bienvenido a FinSight',
      body: 'FinSight responde preguntas sobre tus informes financieros y muestra la página y el fragmento exactos detrás de cada respuesta. Este tour de un minuto explica cómo funciona.',
    },
  },
  {
    en: {
      title: 'How it works, in four steps',
      body: 'Nothing is made up: every answer comes from your own documents.',
      points: [
        'You upload reports (PDF, Word or text).',
        'FinSight reads them, splits them into passages and indexes them.',
        'When you ask, it finds the passages that matter and writes an answer that cites them.',
        'If the documents do not cover the question, it says so instead of guessing.',
      ],
    },
    pt: {
      title: 'Como funciona, em quatro passos',
      body: 'Nada é inventado: toda resposta vem dos seus próprios documentos.',
      points: [
        'Você envia relatórios (PDF, Word ou texto).',
        'O FinSight lê, divide em trechos e indexa.',
        'Quando você pergunta, ele acha os trechos que importam e escreve uma resposta citando-os.',
        'Se os documentos não cobrem a pergunta, ele diz isso em vez de chutar.',
      ],
    },
    es: {
      title: 'Cómo funciona, en cuatro pasos',
      body: 'Nada se inventa: cada respuesta sale de tus propios documentos.',
      points: [
        'Subes informes (PDF, Word o texto).',
        'FinSight los lee, los divide en fragmentos y los indexa.',
        'Cuando preguntas, encuentra los fragmentos relevantes y redacta una respuesta que los cita.',
        'Si los documentos no cubren la pregunta, lo dice en vez de adivinar.',
      ],
    },
  },
  {
    target: 'nav-documents',
    placement: 'right',
    en: {
      title: 'Documents: start here',
      body: 'Upload annual or quarterly reports. Indexing takes from seconds to a minute; the status changes to “Indexed” when the report is ready to be questioned.',
    },
    pt: {
      title: 'Documentos: comece por aqui',
      body: 'Envie relatórios anuais ou trimestrais. A indexação leva de segundos a um minuto; a situação muda para “Indexado” quando o relatório está pronto para receber perguntas.',
    },
    es: {
      title: 'Documentos: empieza aquí',
      body: 'Sube informes anuales o trimestrales. La indexación tarda de segundos a un minuto; el estado cambia a “Indexado” cuando el informe está listo para recibir preguntas.',
    },
  },
  {
    target: 'nav-research',
    placement: 'right',
    en: {
      title: 'Research: ask in plain language',
      body: 'Try “Why did revenue fall in 2024?”. The yellow tags (S1, S2…) in an answer are citations: click one to see the page and the excerpt, or open the original PDF with the passage highlighted.',
    },
    pt: {
      title: 'Pesquisa: pergunte em linguagem natural',
      body: 'Experimente “Por que a receita caiu em 2024?”. As etiquetas amarelas (S1, S2…) na resposta são citações: clique em uma para ver a página e o trecho, ou abra o PDF original com a passagem destacada.',
    },
    es: {
      title: 'Investigación: pregunta en lenguaje natural',
      body: 'Prueba “¿Por qué cayó el ingreso en 2024?”. Las etiquetas amarillas (S1, S2…) de la respuesta son citas: haz clic en una para ver la página y el fragmento, o abre el PDF original con el pasaje resaltado.',
    },
  },
  {
    target: 'nav-compare',
    placement: 'right',
    en: {
      title: 'Compare: reports side by side',
      body: 'Pick two or more reports and see revenue, income and debt next to each other. The numbers come from the tables and are calculated by code, never by the AI.',
    },
    pt: {
      title: 'Comparar: relatórios lado a lado',
      body: 'Escolha dois ou mais relatórios e veja receita, lucro e dívida lado a lado. Os números vêm das tabelas e são calculados por código, nunca pela IA.',
    },
    es: {
      title: 'Comparar: informes lado a lado',
      body: 'Elige dos o más informes y mira ingresos, utilidad y deuda lado a lado. Las cifras salen de las tablas y las calcula el código, nunca la IA.',
    },
  },
  {
    target: 'nav-evaluation',
    placement: 'right',
    en: {
      title: 'Evaluation: how much to trust it',
      body: 'Shows how well the search finds the right passages, measured on test questions. Use it to compare settings before changing them.',
    },
    pt: {
      title: 'Avaliação: quanto confiar',
      body: 'Mostra o quanto a busca acha os trechos certos, medido em perguntas de teste. Use para comparar configurações antes de mudá-las.',
    },
    es: {
      title: 'Evaluación: cuánto confiar',
      body: 'Muestra qué tan bien la búsqueda encuentra los fragmentos correctos, medido con preguntas de prueba. Úsala para comparar ajustes antes de cambiarlos.',
    },
  },
  {
    target: 'org-switcher',
    placement: 'right',
    en: {
      title: 'Organizations: one workspace per company',
      body: 'Each organization is a separate workspace, for example one per company or client. Documents are never shared between them. Create a new one from this menu.',
    },
    pt: {
      title: 'Organizações: um workspace por empresa',
      body: 'Cada organização é um workspace separado, por exemplo um por empresa ou cliente. Os documentos nunca são compartilhados entre elas. Crie uma nova neste menu.',
    },
    es: {
      title: 'Organizaciones: un espacio por empresa',
      body: 'Cada organización es un espacio de trabajo separado, por ejemplo uno por empresa o cliente. Los documentos nunca se comparten entre ellas. Crea una nueva desde este menú.',
    },
  },
  {
    target: 'nav-settings',
    placement: 'right',
    en: {
      title: 'Settings: choose the AI',
      body: 'Pick the language model (Claude, GPT, Gemini, a local Ollama model or any OpenAI-compatible service) and tune how the search works.',
    },
    pt: {
      title: 'Configurações: escolha a IA',
      body: 'Escolha o modelo de linguagem (Claude, GPT, Gemini, um modelo local no Ollama ou qualquer serviço compatível com OpenAI) e ajuste como a busca funciona.',
    },
    es: {
      title: 'Configuración: elige la IA',
      body: 'Elige el modelo de lenguaje (Claude, GPT, Gemini, un modelo local en Ollama o cualquier servicio compatible con OpenAI) y ajusta cómo funciona la búsqueda.',
    },
  },
  {
    target: 'topbar-controls',
    placement: 'bottom',
    en: {
      title: 'Help, theme and language',
      body: 'Reopen this tour with the ? button, switch between light and dark, and change the language (English, Português, Español). Your account menu is the round button.',
    },
    pt: {
      title: 'Ajuda, tema e idioma',
      body: 'Reabra este tour no botão ?, alterne entre claro e escuro e troque o idioma (English, Português, Español). O menu da sua conta é o botão redondo.',
    },
    es: {
      title: 'Ayuda, tema e idioma',
      body: 'Vuelve a abrir este tour con el botón ?, alterna entre claro y oscuro y cambia el idioma (English, Português, Español). El menú de tu cuenta es el botón redondo.',
    },
  },
  {
    to: '/documents?upload=1',
    en: {
      title: 'Ready? Upload your first report',
      body: 'Any annual or quarterly report in PDF works. Then go to Research and ask your first question.',
      cta: 'Upload a report',
    },
    pt: {
      title: 'Pronto? Envie seu primeiro relatório',
      body: 'Qualquer relatório anual ou trimestral em PDF serve. Depois vá em Pesquisa e faça sua primeira pergunta.',
      cta: 'Enviar um relatório',
    },
    es: {
      title: '¿Listo? Sube tu primer informe',
      body: 'Sirve cualquier informe anual o trimestral en PDF. Luego ve a Investigación y haz tu primera pregunta.',
      cta: 'Subir un informe',
    },
  },
]

export function tourSteps(lang: Lang): TourStep[] {
  return DEFS.map((d) => {
    const x = d[lang]
    return {
      target: d.target,
      placement: d.placement,
      title: x.title,
      body: x.body,
      points: x.points,
      cta: x.cta && d.to ? { label: x.cta, to: d.to } : undefined,
    }
  })
}

const KEY = 'finsight.tour.v1'
export function tourDone(): boolean {
  try {
    return localStorage.getItem(KEY) === 'done'
  } catch {
    return true
  }
}
export function markTourDone(): void {
  try {
    localStorage.setItem(KEY, 'done')
  } catch {
    /* sem armazenamento */
  }
}
