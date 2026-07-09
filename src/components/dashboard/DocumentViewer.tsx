import React, { useState, useEffect, useRef } from 'react';
import { X, ArrowDown, FileText, ExternalLink } from 'lucide-react';
import Papa from 'papaparse';
import * as XLSX from 'xlsx';
import { renderAsync } from 'docx-preview';
import { getDocumentStrategy, getProxyUrl, type DocumentStrategy } from '@/lib/document-strategy';

interface DocumentViewerProps {
  url: string;
  fileName: string;
  isVisible: boolean;
  onClose: () => void;
  onDownload: () => void;
}

interface CSVData {
  fields: string[];
  data: any[][];
}

interface SpreadsheetData {
  sheets: Record<string, any[][]>;
  sheetNames: string[];
  activeSheet: string;
}

export const DocumentViewer: React.FC<DocumentViewerProps> = ({
  url,
  fileName,
  isVisible,
  onClose,
  onDownload,
}) => {
  const [strategy, setStrategy] = useState<DocumentStrategy>("unsupported");
  const [proxyUrl, setProxyUrl] = useState<string>("");
  const [csvData, setCsvData] = useState<CSVData | null>(null);
  const [spreadsheetData, setSpreadsheetData] = useState<SpreadsheetData | null>(null);
  const [docxBuffer, setDocxBuffer] = useState<ArrayBuffer | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const docxContainerRef = useRef<HTMLDivElement | null>(null);

  const ensureFileExtension = (name: string, strategyType: DocumentStrategy) => {
    const base = (name || 'document').trim();
    if (strategyType === "proxy-csv") {
      return base.toLowerCase().endsWith('.csv') ? base : `${base}.csv`;
    }
    if (strategyType === "proxy-xlsx") {
      return /\.(xlsx|xls)$/i.test(base) ? base : `${base}.xlsx`;
    }
    if (strategyType === "proxy-docx") {
      return base.toLowerCase().endsWith('.docx') ? base : `${base}.docx`;
    }
    if (strategyType === "proxy-pdf") {
      return base.toLowerCase().endsWith('.pdf') ? base : `${base}.pdf`;
    }
    return base;
  };

  const getDownloadFileName = () => {
    return ensureFileExtension(fileName || 'document', strategy);
  };

  const getPrimaryActionLabel = () => {
    if (strategy === "proxy-pdf") return "Download PDF";
    if (strategy === "proxy-csv") return "Download CSV";
    if (strategy === "proxy-xlsx") return "Download Excel";
    if (strategy === "proxy-docx") return "Download Word";
    if (strategy === "proxy-file") return "Download File";
    return "Open in Browser";
  };

  // Context-specific action handlers
  const handleViewerDownload = () => {
    if (strategy === "proxy-pdf" || strategy === "proxy-csv" || strategy === "proxy-xlsx" || strategy === "proxy-docx" || strategy === "proxy-file") {
      const link = document.createElement('a');
      link.href = proxyUrl || url;
      link.download = getDownloadFileName();
      link.target = '_blank';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      return;
    }
    window.open(url, '_blank', 'noopener,noreferrer');
  };

  // Determine document strategy
  useEffect(() => {
    if (!url || !isVisible) return;
    
    const docInfo = getDocumentStrategy(url, fileName);
    setStrategy(docInfo.strategy);
    
    setCsvData(null);
    setSpreadsheetData(null);
    setDocxBuffer(null);

    if (
      docInfo.strategy === "proxy-pdf" ||
      docInfo.strategy === "proxy-csv" ||
      docInfo.strategy === "proxy-xlsx" ||
      docInfo.strategy === "proxy-docx" ||
      docInfo.strategy === "proxy-file"
    ) {
      const resolvedName = ensureFileExtension(fileName || docInfo.fileName || 'document', docInfo.strategy);
      setProxyUrl(getProxyUrl(url, resolvedName));
    }
    
    setLoading(true);
    setError(null);
  }, [url, fileName, isVisible]);

  // For PDF documents using iframe, we don't need to load with PDF.js
  // The iframe will handle loading directly from the proxy URL
  useEffect(() => {
  if ((strategy === "proxy-pdf" || strategy === "proxy-file") && proxyUrl && isVisible) {
      setLoading(false); // No need to wait for PDF.js loading
    }
  }, [strategy, proxyUrl, isVisible]);

  // Load CSV data using Papa Parse
  useEffect(() => {
    if (strategy !== "proxy-csv" || !proxyUrl || !isVisible) return;
    
    const loadCSV = async () => {
      try {
        setLoading(true);
        setError(null);
        
        const response = await fetch(proxyUrl);
        
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }
        
        const text = await response.text();
        
        Papa.parse(text, {
          header: true,
          skipEmptyLines: true,
          complete: (results) => {
            if (results.data && results.data.length > 0) {
              const fields = Object.keys(results.data[0]);
              const data = results.data.map((row: any) => fields.map(field => row[field] || ''));
              setCsvData({ fields, data });
            } else {
              setError('No data found in CSV file');
            }
            setLoading(false);
          },
          error: (error) => {
            console.error('Error parsing CSV:', error);
            setError(`Failed to parse CSV: ${error.message}`);
            setLoading(false);
          }
        });
      } catch (err: any) {
        console.error('Error loading CSV:', err);
        setError(`Failed to load CSV: ${err.message || 'Unknown error'}`);
        setLoading(false);
      }
    };
    
    loadCSV();
  }, [strategy, proxyUrl, isVisible]);

  // Load Excel workbooks using SheetJS.
  useEffect(() => {
    if (strategy !== "proxy-xlsx" || !proxyUrl || !isVisible) return;

    const loadWorkbook = async () => {
      try {
        setLoading(true);
        setError(null);

        const response = await fetch(proxyUrl);
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        const buffer = await response.arrayBuffer();
        const workbook = XLSX.read(buffer, { type: 'array' });
        const sheets: Record<string, any[][]> = {};

        workbook.SheetNames.forEach((sheetName) => {
          const worksheet = workbook.Sheets[sheetName];
          sheets[sheetName] = XLSX.utils.sheet_to_json(worksheet, { header: 1, defval: '' }) as any[][];
        });

        if (!workbook.SheetNames.length) {
          setError('No sheets found in Excel file');
          return;
        }

        setSpreadsheetData({
          sheets,
          sheetNames: workbook.SheetNames,
          activeSheet: workbook.SheetNames[0],
        });
        setLoading(false);
      } catch (err: any) {
        console.error('Error loading Excel:', err);
        setError(`Failed to load Excel: ${err.message || 'Unknown error'}`);
        setLoading(false);
      }
    };

    loadWorkbook();
  }, [strategy, proxyUrl, isVisible]);

  // Fetch Word documents and render them with docx-preview.
  useEffect(() => {
    if (strategy !== "proxy-docx" || !proxyUrl || !isVisible) return;

    const loadDocx = async () => {
      try {
        setLoading(true);
        setError(null);

        const response = await fetch(proxyUrl);
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        setDocxBuffer(await response.arrayBuffer());
        setLoading(false);
      } catch (err: any) {
        console.error('Error loading Word document:', err);
        setError(`Failed to load Word document: ${err.message || 'Unknown error'}`);
        setLoading(false);
      }
    };

    loadDocx();
  }, [strategy, proxyUrl, isVisible]);

  useEffect(() => {
    if (strategy !== "proxy-docx" || !docxBuffer || !docxContainerRef.current || !isVisible) return;

    const container = docxContainerRef.current;
    container.innerHTML = '';

    renderAsync(docxBuffer, container, undefined, {
      className: 'docx-preview',
      inWrapper: true,
      ignoreWidth: false,
      ignoreHeight: false,
      breakPages: true,
    }).catch((err) => {
      console.error('Error rendering Word document:', err);
      setError(`Failed to render Word document: ${err.message || 'Unknown error'}`);
    });
  }, [strategy, docxBuffer, isVisible]);

  // Handle external documents (bidplus.gem.gov.in)
  const handleExternalDocument = () => {
    window.open(url, "_blank", "noopener,noreferrer");
  };

  if (!isVisible) return null;

  // Render loading state
  if (
    loading &&
    (
      strategy === "proxy-pdf" ||
      strategy === "proxy-csv" ||
      strategy === "proxy-xlsx" ||
      strategy === "proxy-docx" ||
      strategy === "proxy-file"
    )
  ) {
    return (
      <div className="document-viewer-overlay" onClick={onClose}>
        <div className="document-viewer-modal" onClick={(e) => e.stopPropagation()}>
          <div className="document-viewer-header">
            <div>
              <h3 className="font-semibold text-lg">{fileName || 'Document Viewer'}</h3>
              <p className="text-sm text-muted-foreground mt-1">Loading...</p>
            </div>
            <div className="flex gap-2">
              <button onClick={handleViewerDownload} className="download-button">
                <ArrowDown className="h-4 w-4" />
                {getPrimaryActionLabel()}
              </button>
              <button onClick={onClose} className="close-button">
                <X className="h-5 w-5" />
              </button>
            </div>
          </div>
          <div className="document-viewer-content">
            <div className="document-viewer-error">
              <div className="flex flex-col items-center gap-3">
                <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent"></div>
                <p className="text-muted-foreground">Loading document...</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Render error state
  if (error) {
    return (
      <div className="document-viewer-overlay" onClick={onClose}>
        <div className="document-viewer-modal" onClick={(e) => e.stopPropagation()}>
          <div className="document-viewer-header">
            <div>
              <h3 className="font-semibold text-lg">{fileName || 'Document Viewer'}</h3>
              <p className="text-sm text-muted-foreground mt-1">Error</p>
            </div>
            <div className="flex gap-2">
              <button onClick={handleViewerDownload} className="download-button">
                <ArrowDown className="h-4 w-4" />
                {getPrimaryActionLabel()}
              </button>
              <button onClick={onClose} className="close-button">
                <X className="h-5 w-5" />
              </button>
            </div>
          </div>
          <div className="document-viewer-content">
            <div className="document-viewer-error">
              <div className="flex flex-col items-center gap-3 text-center">
                <FileText className="h-12 w-12 text-muted-foreground" />
                <p className="text-muted-foreground">{error}</p>
                <button onClick={handleViewerDownload} className="download-button mt-4">
                  <ArrowDown className="h-4 w-4" />
                  {getPrimaryActionLabel()}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Render external document modal
  if (strategy === "external") {
    return (
      <div className="document-viewer-overlay" onClick={onClose}>
        <div className="document-viewer-modal" onClick={(e) => e.stopPropagation()}>
          <div className="document-viewer-header">
            <div>
              <h3 className="font-semibold text-lg">{fileName || 'Document Viewer'}</h3>
              <p className="text-sm text-muted-foreground mt-1">Secure Document</p>
            </div>
            <button onClick={onClose} className="close-button">
              <X className="h-5 w-5" />
            </button>
          </div>
          <div className="document-viewer-content">
            <div className="document-viewer-error">
              <div className="flex flex-col items-center gap-4 text-center p-8">
                <FileText className="h-16 w-16 text-muted-foreground" />
                <div>
                  <h3 className="text-lg font-semibold mb-2">GeM Session Required</h3>
                  <p className="text-muted-foreground mb-6">
                    This document requires GeM authentication and cannot be viewed directly.
                  </p>
                </div>
                <button 
                  onClick={handleExternalDocument}
                  className="inline-flex items-center gap-2 px-6 py-3 bg-primary text-primary-foreground rounded-lg hover:bg-primary/90 transition-colors"
                >
                  <ExternalLink className="h-5 w-5" />
                  Open in Secure New Tab
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Render unsupported document
  if (strategy === "unsupported" || strategy === "proxy-file") {
    return (
      <div className="document-viewer-overlay" onClick={onClose}>
        <div className="document-viewer-modal" onClick={(e) => e.stopPropagation()}>
          <div className="document-viewer-header">
            <div>
              <h3 className="font-semibold text-lg">{fileName || 'Document Viewer'}</h3>
              <p className="text-sm text-muted-foreground mt-1">{strategy === "proxy-file" ? "File Download" : "Unsupported"}</p>
            </div>
            <div className="flex gap-2">
              <button onClick={handleViewerDownload} className="download-button">
                <ArrowDown className="h-4 w-4" />
                {getPrimaryActionLabel()}
              </button>
              <button onClick={onClose} className="close-button">
                <X className="h-5 w-5" />
              </button>
            </div>
          </div>
          <div className="document-viewer-content">
            <div className="document-viewer-error">
              <div className="flex flex-col items-center gap-3 text-center">
                <FileText className="h-12 w-12 text-muted-foreground" />
                <p className="text-muted-foreground">Preview not available for this file type</p>
                <button onClick={handleViewerDownload} className="download-button mt-4">
                  <ArrowDown className="h-4 w-4" />
                  {getPrimaryActionLabel()}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Render Excel document
  if (strategy === "proxy-xlsx" && spreadsheetData) {
    const rows = spreadsheetData.sheets[spreadsheetData.activeSheet] || [];
    const maxColumns = Math.max(0, ...rows.map((row) => row.length));

    return (
      <div className="document-viewer-overlay" onClick={onClose}>
        <div className="document-viewer-modal" onClick={(e) => e.stopPropagation()}>
          <div className="document-viewer-header">
            <div>
              <h3 className="font-semibold text-lg">{fileName || 'Document Viewer'}</h3>
              <p className="text-sm text-muted-foreground mt-1">Excel Workbook</p>
            </div>
            <div className="flex gap-2">
              <button onClick={handleViewerDownload} className="download-button">
                <ArrowDown className="h-4 w-4" />
                {getPrimaryActionLabel()}
              </button>
              <button onClick={onClose} className="close-button">
                <X className="h-5 w-5" />
              </button>
            </div>
          </div>
          <div className="document-viewer-content">
            <div className="flex h-full flex-col overflow-hidden">
              <div className="flex flex-wrap gap-2 border-b border-border bg-card p-3">
                {spreadsheetData.sheetNames.map((sheetName) => (
                  <button
                    key={sheetName}
                    type="button"
                    onClick={() =>
                      setSpreadsheetData((prev) => prev ? { ...prev, activeSheet: sheetName } : prev)
                    }
                    className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                      spreadsheetData.activeSheet === sheetName
                        ? 'border-primary bg-primary text-primary-foreground'
                        : 'border-border bg-muted text-muted-foreground hover:bg-primary/10'
                    }`}
                  >
                    {sheetName}
                  </button>
                ))}
              </div>
              <div className="flex-1 overflow-auto">
                <table className="min-w-full border-collapse text-sm">
                  <tbody>
                    {rows.map((row, rowIndex) => (
                      <tr key={rowIndex} className={rowIndex === 0 ? 'bg-muted/70' : 'hover:bg-muted/30'}>
                        {Array.from({ length: maxColumns }).map((_, cellIndex) => {
                          const cell = row[cellIndex] ?? '';
                          return (
                            <td
                              key={cellIndex}
                              title={String(cell)}
                              className={`max-w-sm border border-border px-3 py-2 align-top text-foreground ${
                                rowIndex === 0 ? 'font-medium text-muted-foreground' : ''
                              }`}
                            >
                              <span className="line-clamp-3 whitespace-pre-wrap">{String(cell)}</span>
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div className="border-t p-3 text-center text-sm text-muted-foreground">
                  Sheet rows: {rows.length}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Render Word document
  if (strategy === "proxy-docx") {
    return (
      <div className="document-viewer-overlay" onClick={onClose}>
        <div className="document-viewer-modal" onClick={(e) => e.stopPropagation()}>
          <div className="document-viewer-header">
            <div>
              <h3 className="font-semibold text-lg">{fileName || 'Document Viewer'}</h3>
              <p className="text-sm text-muted-foreground mt-1">Word Document</p>
            </div>
            <div className="flex gap-2">
              <button onClick={handleViewerDownload} className="download-button">
                <ArrowDown className="h-4 w-4" />
                {getPrimaryActionLabel()}
              </button>
              <button onClick={onClose} className="close-button">
                <X className="h-5 w-5" />
              </button>
            </div>
          </div>
          <div className="document-viewer-content">
            <div className="h-full overflow-auto bg-muted/40 p-4">
              <div ref={docxContainerRef} className="mx-auto max-w-5xl bg-white text-black shadow-sm" />
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Render PDF document using iframe (browser-native PDF viewer)
  if (strategy === "proxy-pdf") {
    return (
      <div className="document-viewer-overlay" onClick={onClose}>
        <div className="document-viewer-modal" onClick={(e) => e.stopPropagation()}>
          <div className="document-viewer-header">
            <div>
              <h3 className="font-semibold text-lg">{fileName || 'Document Viewer'}</h3>
              <p className="text-sm text-muted-foreground mt-1">PDF Document</p>
            </div>
            <div className="flex gap-2">
              <button onClick={handleViewerDownload} className="download-button">
                <ArrowDown className="h-4 w-4" />
                Download PDF
              </button>
              <button onClick={onClose} className="close-button">
                <X className="h-5 w-5" />
              </button>
            </div>
          </div>
          <div className="document-viewer-content">
            <div className="flex flex-col h-full">
              <div className="flex-1 overflow-auto">
                <iframe
                  src={proxyUrl}
                  title={fileName}
                  className="w-full h-full min-h-[70vh] border-0"
                  style={{ minHeight: '70vh' }}
                  onError={() => setError('Failed to load PDF document')}
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Render CSV document
  if (strategy === "proxy-csv" && csvData) {
    return (
      <div className="document-viewer-overlay" onClick={onClose}>
        <div className="document-viewer-modal" onClick={(e) => e.stopPropagation()}>
          <div className="document-viewer-header">
            <div>
              <h3 className="font-semibold text-lg">{fileName || 'Document Viewer'}</h3>
              <p className="text-sm text-muted-foreground mt-1">CSV Data</p>
            </div>
            <div className="flex gap-2">
              <button onClick={handleViewerDownload} className="download-button">
                <ArrowDown className="h-4 w-4" />
                {getPrimaryActionLabel()}
              </button>
              <button onClick={onClose} className="close-button">
                <X className="h-5 w-5" />
              </button>
            </div>
          </div>
          <div className="document-viewer-content">
            <div className="h-full overflow-auto">
              <div className="min-w-full inline-block align-middle">
                <table className="min-w-full divide-y divide-border">
                  <thead className="bg-muted sticky top-0 z-10">
                    <tr>
                      {csvData.fields.map((field, index) => (
                        <th
                          key={index}
                          className="px-4 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider"
                        >
                          {field}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="bg-card divide-y divide-border">
                    {csvData.data.map((row, rowIndex) => (
                      <tr key={rowIndex} className="hover:bg-accent">
                        {row.map((cell, cellIndex) => (
                          <td
                            key={cellIndex}
                            className="px-4 py-3 text-sm text-foreground max-w-xs truncate"
                            title={cell}
                          >
                            {cell}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div className="p-4 text-center text-sm text-muted-foreground border-t">
                  Total rows: {csvData.data.length}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return null;
};
