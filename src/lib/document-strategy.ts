export type DocumentStrategy =
  | "proxy-pdf"
  | "proxy-csv"
  | "proxy-xlsx"
  | "proxy-docx"
  | "proxy-file"
  | "external"
  | "unsupported";

export interface DocumentInfo {
  strategy: DocumentStrategy;
  cleanUrl: string;
  fileName: string;
  mimeType: string;
}

const getFileExtensionFromName = (value: string): string => {
  const match = String(value || '').trim().match(/\.([a-z0-9]+)(?:$|[?#])/i);
  return match ? match[1].toLowerCase() : '';
};

const getInferredExtension = (url: string, fileName: string = ""): string => {
  const urlObj = new URL(url);
  const pathExtension = getFileExtensionFromName(urlObj.pathname);
  if (pathExtension) return pathExtension;

  const queryCandidates = [
    urlObj.searchParams.get('fileDownloadPath'),
    urlObj.searchParams.get('filename'),
    urlObj.searchParams.get('fileName'),
    urlObj.searchParams.get('name'),
  ].filter(Boolean) as string[];

  for (const candidate of queryCandidates) {
    const decoded = decodeURIComponent(candidate);
    const candidateExtension = getFileExtensionFromName(decoded);
    if (candidateExtension) return candidateExtension;
  }

  const fileNameExtension = getFileExtensionFromName(fileName);
  if (fileNameExtension) return fileNameExtension;

  const fallbackCleanUrl = urlObj.toString().split('?')[0].toLowerCase();
  return getFileExtensionFromName(fallbackCleanUrl);
};

export const getDocumentStrategy = (url: string, fileName: string = ""): DocumentInfo => {
  if (!url) {
    return {
      strategy: "unsupported",
      cleanUrl: "",
      fileName: fileName || "document",
      mimeType: "application/octet-stream"
    };
  }

  // Clean URL by removing query parameters
  const cleanUrl = url.split('?')[0].toLowerCase();
  const domain = new URL(url).hostname.toLowerCase();
  
  // Extract file extension from the path first, then from query params like fileDownloadPath.
  const extension = getInferredExtension(url, fileName);
  const name = fileName || cleanUrl.split('/').pop() || 'document';

  // Check if it's a known GeM document type based on URL patterns
  const isSpecDoc = cleanUrl.includes('specification') || fileName.toLowerCase().includes('specification');
  const isBoqDoc = cleanUrl.includes('boq') || fileName.toLowerCase().includes('boq') || cleanUrl.includes('boqlineitemsdocument');
  const isBidDoc = cleanUrl.includes('document') || fileName.toLowerCase().includes('document');
  
  // Strategy 1: GeM document domains - use proxy
  if (domain.includes('mkp.gem.gov.in') || domain.includes('fulfilment.gem.gov.in')) {
    // Prioritize specification documents as PDF, even if they contain 'boq' in the context
    if (isSpecDoc) {
      return {
        strategy: "proxy-pdf",
        cleanUrl: cleanUrl,
        fileName: name,
        mimeType: "application/pdf"
      };
    }
    // Check for BOQ CSV files based on URL patterns
    else if (extension === 'csv' || isBoqDoc) {
      return {
        strategy: "proxy-csv",
        cleanUrl: cleanUrl,
        fileName: name,
        mimeType: "text/csv"
      };
    }
    // Other file types: proxy download
    else if (["xls", "xlsx"].includes(extension)) {
      return {
        strategy: "proxy-xlsx",
        cleanUrl: cleanUrl,
        fileName: name,
        mimeType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
      };
    }
    else if (extension === "docx") {
      return {
        strategy: "proxy-docx",
        cleanUrl: cleanUrl,
        fileName: name,
        mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
      };
    }
    else if (["doc", "ppt", "pptx"].includes(extension)) {
      return {
        strategy: "proxy-file",
        cleanUrl: cleanUrl,
        fileName: name,
        mimeType: "application/octet-stream"
      };
    }
    // Default to PDF for other GeM document links
    else {
      return {
        strategy: "proxy-pdf",
        cleanUrl: cleanUrl,
        fileName: name,
        mimeType: "application/pdf"
      };
    }
  }

  // Strategy 2: bidplus.gem.gov.in domain - treat as PDF (can be proxied with authentication)
  if (domain.includes('bidplus.gem.gov.in')) {
    // If it's a direct PDF (like upload_nas/biddoc), use proxy viewer
    if (extension === 'pdf') {
      return {
        strategy: "proxy-pdf",
        cleanUrl: cleanUrl,
        fileName: name,
        mimeType: "application/pdf"
      };
    }
    // Non-PDF files on bidplus: use proxy download
    if (["doc", "docx", "xls", "xlsx", "ppt", "pptx", "csv"].includes(extension)) {
      if (["xls", "xlsx"].includes(extension)) {
        return {
          strategy: "proxy-xlsx",
          cleanUrl: cleanUrl,
          fileName: name,
          mimeType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        };
      }
      if (extension === "docx") {
        return {
          strategy: "proxy-docx",
          cleanUrl: cleanUrl,
          fileName: name,
          mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        };
      }
      return {
        strategy: extension === "csv" ? "proxy-csv" : "proxy-file",
        cleanUrl: cleanUrl,
        fileName: name,
        mimeType: extension === "csv" ? "text/csv" : "application/octet-stream"
      };
    }
    // Check if it's a Bid Document
    if (fileName.toLowerCase().includes('bid document') || fileName.toLowerCase().includes('document')) {
      return {
        strategy: "proxy-pdf",
        cleanUrl: cleanUrl,
        fileName: name,
        mimeType: "application/pdf"
      };
    }
    // Default to external for other bidplus documents
    return {
      strategy: "external",
      cleanUrl: cleanUrl,
      fileName: name,
      mimeType: "application/pdf"
    };
  }

  // Strategy 3: Unsupported domains or types
  return {
    strategy: "unsupported",
    cleanUrl: cleanUrl,
    fileName: name,
    mimeType: "application/octet-stream"
  };
};

const sanitizeFileName = (value: string) => {
  return (value || 'document.pdf')
    .replace(/[\\/:*?"<>|#%]/g, '-')
    .replace(/\s+/g, '_')
    .trim();
};

export const getProxyUrl = (originalUrl: string, fileName: string = 'document.pdf'): string => {
  const encodedUrl = encodeURIComponent(originalUrl);
  const token = localStorage.getItem('token') || '';
  const encodedToken = encodeURIComponent(token);
  const safeName = sanitizeFileName(fileName);
  const encodedName = encodeURIComponent(safeName);
  return `/api/proxy-document/${encodedName}?url=${encodedUrl}&token=${encodedToken}`;
};
