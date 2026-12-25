const MAX_FILE_BYTES = 5 * 1024 * 1024

async function readPdf(file) {
  // Loaded only when someone picks a PDF, so the first page load stays small
  const [pdfjs, { default: workerUrl }] = await Promise.all([
    import('pdfjs-dist'),
    import('pdfjs-dist/build/pdf.worker.min.mjs?url'),
  ])
  pdfjs.GlobalWorkerOptions.workerSrc = workerUrl

  const task = pdfjs.getDocument({ data: await file.arrayBuffer() })
  try {
    const pdf = await task.promise
    const pages = []
    for (let n = 1; n <= pdf.numPages; n++) {
      const { items } = await (await pdf.getPage(n)).getTextContent()
      pages.push(items.map((item) => item.str + (item.hasEOL ? '\n' : '')).join(''))
    }
    return pages.join('\n')
  } finally {
    task.destroy()
  }
}

// Files are read in the browser and never uploaded; only the text is sent for analysis
export async function readFile(file) {
  if (file.size > MAX_FILE_BYTES) throw new Error('Please choose a file under 5 MB.')

  const isPdf = file.name.toLowerCase().endsWith('.pdf')
  const text = await (isPdf ? readPdf(file) : file.text()).catch(() => {
    throw new Error('Could not read this file. Please paste the text instead.')
  })
  if (!text.trim()) {
    throw new Error('No text found. If this is a scanned PDF, please paste the text instead.')
  }
  return text.trim()
}
