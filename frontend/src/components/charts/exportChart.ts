function safeFilename(title: string, ext: string): string {
  const cleaned = title.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '')
  return `${cleaned || 'rowhouse_chart'}.${ext}`
}

function findChartSvg(container: HTMLElement | null): SVGSVGElement | null {
  if (!container) return null
  return container.querySelector('.recharts-wrapper svg') as SVGSVGElement | null
}

function serializeSvg(svg: SVGSVGElement): string {
  const clone = svg.cloneNode(true) as SVGSVGElement
  if (!clone.getAttribute('xmlns')) {
    clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg')
  }
  const rect = svg.getBoundingClientRect()
  const width = Math.max(Math.round(rect.width), 300)
  const height = Math.max(Math.round(rect.height), 220)
  clone.setAttribute('width', String(width))
  clone.setAttribute('height', String(height))

  // Add clean white background rectangle for exported files
  const bg = document.createElementNS('http://www.w3.org/2000/svg', 'rect')
  bg.setAttribute('width', '100%')
  bg.setAttribute('height', '100%')
  bg.setAttribute('fill', '#FFFFFF')
  clone.insertBefore(bg, clone.firstChild)

  return new XMLSerializer().serializeToString(clone)
}

export function exportChartAsSvg(container: HTMLElement | null, title: string): boolean {
  const svg = findChartSvg(container)
  if (!svg) return false
  const source = serializeSvg(svg)
  const blob = new Blob([source], { type: 'image/svg+xml;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = safeFilename(title, 'svg')
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
  return true
}

export async function exportChartAsPng(container: HTMLElement | null, title: string): Promise<boolean> {
  const svg = findChartSvg(container)
  if (!svg) return false
  const rect = svg.getBoundingClientRect()
  const width = Math.max(Math.round(rect.width), 400)
  const height = Math.max(Math.round(rect.height), 260)
  const scale = 2
  const source = serializeSvg(svg)
  const svgBlob = new Blob([source], { type: 'image/svg+xml;charset=utf-8' })
  const svgUrl = URL.createObjectURL(svgBlob)

  return new Promise((resolve) => {
    const img = new Image()
    img.onload = () => {
      const canvas = document.createElement('canvas')
      canvas.width = width * scale
      canvas.height = height * scale
      const ctx = canvas.getContext('2d')
      if (!ctx) {
        URL.revokeObjectURL(svgUrl)
        resolve(false)
        return
      }
      ctx.fillStyle = '#FFFFFF'
      ctx.fillRect(0, 0, canvas.width, canvas.height)
      ctx.scale(scale, scale)
      ctx.drawImage(img, 0, 0, width, height)
      URL.revokeObjectURL(svgUrl)
      canvas.toBlob((blob) => {
        if (!blob) {
          resolve(false)
          return
        }
        const pngUrl = URL.createObjectURL(blob)
        const link = document.createElement('a')
        link.href = pngUrl
        link.download = safeFilename(title, 'png')
        document.body.appendChild(link)
        link.click()
        link.remove()
        setTimeout(() => URL.revokeObjectURL(pngUrl), 1000)
        resolve(true)
      }, 'image/png')
    }
    img.onerror = () => {
      URL.revokeObjectURL(svgUrl)
      resolve(false)
    }
    img.src = svgUrl
  })
}
