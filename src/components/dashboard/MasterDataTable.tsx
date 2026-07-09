import React, { useState, useMemo, useEffect } from 'react';
import { Search, ChevronLeft, ChevronRight, ChevronDown, ChevronUp, ExternalLink, ArrowUpDown, TrendingDown, TrendingUp, DollarSign, ArrowDown, X, Download, Star, Bot } from 'lucide-react';
import type { MasterBid, BidStats } from '@/types/bid';
import { ContractInsights } from './ContractInsights';
import { getFullApiUrl } from '@/lib/api-config';
import { PageTitle, SectionTitle, BodyText, MutedText } from '@/lib/typography';
import { DocumentViewer } from './DocumentViewer';

interface ContractData {
  contract_no: string;
  contract_date: string;
  item_title: string;
  brand: string;
  model: string;
  quantity: number;
  total_value: number;
  unit_price: number;
}

import type { Dispatch, SetStateAction } from 'react';

interface MasterDataTableProps {
  data: MasterBid[];
  stats?: BidStats;
  liveTotalCount?: number;
  expandedBidNo?: string;
  initialBoqActive?: boolean;
  statusFilter?: string;
  onStatusFilterChange?: Dispatch<SetStateAction<string>>;
}

const ITEMS_PER_PAGE = 10;

export function MasterDataTable({ data, stats, liveTotalCount, expandedBidNo, initialBoqActive, statusFilter: propStatusFilter, onStatusFilterChange: propOnStatusFilterChange }: MasterDataTableProps) {
  const [searchQuery, setSearchQuery] = useState(expandedBidNo || '');
  const [keywordFilter, setKeywordFilter] = useState(''); // New keyword filter
  const [fitToProfileFilter, setFitToProfileFilter] = useState(false);
  const [showAdvancedFilters, setShowAdvancedFilters] = useState(true);
  const [companyProfile, setCompanyProfile] = useState<{
    minAvgAnnualTurnover3y?: number | null;
    oemAvgTurnover3y?: number | null;
    yearsOfExperience?: number | null;
    isGovernmentSeller?: boolean | null;
  } | null>(null);
  
  // Use internal state only if external props are not provided
  const [internalStatusFilter, setInternalStatusFilter] = useState('');
  const isControlledByProps = propStatusFilter !== undefined && propOnStatusFilterChange !== undefined;
  
  const getStatusFilter = () => isControlledByProps ? propStatusFilter : internalStatusFilter;
  const handleStatusFilterChange = (value: string | ((prevState: string) => string)) => {
    if (isControlledByProps && typeof propOnStatusFilterChange === 'function') {
      propOnStatusFilterChange(value);
    } else {
      setInternalStatusFilter(value);
    }
  };
  
  const statusFilter = getStatusFilter();
  const setStatusFilter = handleStatusFilterChange;
  // Use either prop-controlled value (if provided) or internal state
  const [internalBoqActiveFilter, setInternalBoqActiveFilter] = useState(initialBoqActive ?? true);
  const [hasUserChangedBoqFilter, setHasUserChangedBoqFilter] = useState(false);
  const boqActiveFilter = hasUserChangedBoqFilter ? internalBoqActiveFilter : (initialBoqActive ?? internalBoqActiveFilter);
  
  // Update internal state when prop changes (only if user hasn't changed it)
  useEffect(() => {
    if (!hasUserChangedBoqFilter && initialBoqActive !== undefined) {
      setInternalBoqActiveFilter(initialBoqActive);
    }
  }, [initialBoqActive, hasUserChangedBoqFilter]);
  const [stateFilter, setStateFilter] = useState(''); // New state filter
  const [ministryFilter, setMinistryFilter] = useState('');
  const [departmentFilter, setDepartmentFilter] = useState('');
  const [organisationFilter, setOrganisationFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [publishDateFilter, setPublishDateFilter] = useState('');
  const [endDateFilter, setEndDateFilter] = useState('');
  const [emdMinFilter, setEmdMinFilter] = useState('');
  const [emdMaxFilter, setEmdMaxFilter] = useState('');
  const [estimatedValueMinFilter, setEstimatedValueMinFilter] = useState('');
  const [estimatedValueMaxFilter, setEstimatedValueMaxFilter] = useState('');
  const [turnoverMinFilter, setTurnoverMinFilter] = useState('');
  const [turnoverMaxFilter, setTurnoverMaxFilter] = useState('');
  const [mseRelaxationFilter, setMseRelaxationFilter] = useState('');
  const [startupRelaxationFilter, setStartupRelaxationFilter] = useState('');
  const [experienceMinFilter, setExperienceMinFilter] = useState('');
  const [experienceMaxFilter, setExperienceMaxFilter] = useState('');
  const [closingSoonFilter, setClosingSoonFilter] = useState(false);
  const [currentPage, setCurrentPage] = useState(1);
  const [expandedRow, setExpandedRow] = useState<string | null>(null);
  const [mobileDetailBid, setMobileDetailBid] = useState<MasterBid | null>(null);
  const [sortConfig, setSortConfig] = useState<{ key: keyof MasterBid | 'score'; direction: 'asc' | 'desc' } | null>({ key: 'score', direction: 'desc' });
  const [contractInsightVisible, setContractInsightVisible] = useState<string | null>(null);
  const [contractInsightLoading, setContractInsightLoading] = useState<Record<string, boolean>>({});
  const [contractData, setContractData] = useState<Record<string, ContractData[]>>({});
  const [favoriteBidNos, setFavoriteBidNos] = useState<Set<string>>(new Set());
  
  // Document Viewer State

  const [contractSearchCategories, setContractSearchCategories] = useState<Record<string, string[]>>({});
  const [stateCityMap, setStateCityMap] = useState<Record<string, string[]> | null>(null); // State-city mapping
  const [availableStates, setAvailableStates] = useState<string[]>([]); // Available states for the dropdown

  const [documentViewerVisible, setDocumentViewerVisible] = useState(false);
  const [currentDocumentUrl, setCurrentDocumentUrl] = useState('');
  const [currentDocumentName, setCurrentDocumentName] = useState('');
  const [documentLoading, setDocumentLoading] = useState(false);
  const [aiAnalysisVisible, setAiAnalysisVisible] = useState(false);
  const [aiAnalysisLoading, setAiAnalysisLoading] = useState(false);
  const [aiAnalysisBidNo, setAiAnalysisBidNo] = useState('');
  const [aiAnalysisText, setAiAnalysisText] = useState('');
  const [aiAnalysisError, setAiAnalysisError] = useState('');
  const [expiredRelevantData, setExpiredRelevantData] = useState<MasterBid[]>([]);
  const [expiredRelevantCount, setExpiredRelevantCount] = useState<number | null>(null);

  const isExpiredStatusSelected = String(statusFilter || '').trim().toLowerCase() === 'expired';
  const sourceData = isExpiredStatusSelected ? expiredRelevantData : data;
  const totalRecords = isExpiredStatusSelected
    ? (expiredRelevantCount ?? expiredRelevantData.length)
    : (liveTotalCount ?? data.length);

  const openDocumentViewer = (url: string, name: string) => {
    setCurrentDocumentUrl(url);
    setCurrentDocumentName(name);
    setDocumentLoading(true);
    setDocumentViewerVisible(true);
  };

  const closeDocumentViewer = () => {
    setDocumentViewerVisible(false);
    setCurrentDocumentUrl('');
    setCurrentDocumentName('');
    setDocumentLoading(false);
  };

  const mapApiRowToMasterBid = (item: any): MasterBid => ({
    bidNo: item.bid_no || 'N/A',
    keyword: item.keyword || 'N/A',
    matchedKeywords: parseMatchedKeywords(item.why_relevant, item.keyword),
    score: item.score || 0,
    endDate: item.end_date || 'N/A',
    documentLink: item.document_link || '',
    bidStartDate: item.bid_start_datetime || 'N/A',
    bidEndDateTime: item.bid_end_datetime || 'N/A',
    bidOpeningDateTime: item.bid_opening_datetime || 'N/A',
    emdAmount: item.emd_amount || 'N/A',
    epbgPercentage: item.epbg_percentage || 'N/A',
    bidOfferValidity: item.bid_offer_validity || 'N/A',
    ministryStateName: item.ministry_state_name || 'N/A',
    departmentName: item.department_name || 'N/A',
    organisationName: item.organisation_name || 'N/A',
    officeName: item.office_name || 'N/A',
    consigneeCity: item.consignee_city || '',
    totalQuantity: item.total_quantity || 'N/A',
    itemCategory: item.item_category || 'N/A',
    minAnnualTurnover: item.min_avg_annual_turnover || 'N/A',
    oemAnnualTurnover: item.oem_avg_turnover || 'N/A',
    yearsExperience: item.years_of_experience || 'N/A',
    mseRelaxation: item.mse_relaxation || 'N/A',
    startupRelaxation: item.startup_relaxation || 'N/A',
    documentsRequired: item.documents_required || 'N/A',
    showDocumentsToBidders: item.show_documents_to_all_bidders || 'N/A',
    minBidsForExtension: item.min_bids_to_disable_auto_extension || 'N/A',
    autoExtensionCount: item.number_of_auto_extension_count || 'N/A',
    bidToRaEnabled: item.bid_to_ra_enabled || 'N/A',
    raQualificationRule: item.ra_qualification_rule || 'N/A',
    typeOfBid: item.type_of_bid || 'N/A',
    technicalClarificationTime: item.tech_clarification_time || 'N/A',
    inspectionRequired: item.inspection_required || 'N/A',
    estimatedBidValue: item.estimated_bid_value || 'N/A',
    paymentTimelines: item.payment_timelines || 'N/A',
    durationOfEpbg: item.duration_of_epbg || 'N/A',
    boqTitle: item.boq_title || item.BOQ_Title || item['BOQ Title'] || item.boqTitle || '',
    boqDetailDocument: item.boq_detail_document || '',
    specificationDocument: item.specification_document || '',
    buyerAddedBidSpecificAtc: item.buyer_added_bid_specific_atc || item.buyerAddedBidSpecificAtc || '',
    preBidDetail: item.pre_bid_detail || item.preBidDetail || '',
    additionalQualificationLinks: item.additional_qualification_links || item.additionalQualificationLinks || '',
    participationRestrictedToGovernmentSeller: item.participation_restricted_to_government_seller || '',
    relevantCategories: item.gem_relevant_categories || item.relevant_categories_selected_for_notification || '',
    searchedResult: item.searched_result_generated_in_gemarpts || '',
    bidStatus: item.bid_status || 'Active',
    extensionCount: Number(item.extension_count || 0),
    verificationStatus: item.verification_status || 'Verified',
    lastSeenDate: item.last_seen_date || new Date().toLocaleDateString('en-GB'),
    createdDate: item.created_date || item.created_at || item.createdDate || item.createdAt || '',
  });

  useEffect(() => {
    let isCancelled = false;

    const loadExpiredRelevantBids = async () => {
      if (!isExpiredStatusSelected) {
        setExpiredRelevantData([]);
        setExpiredRelevantCount(null);
        return;
      }

      try {
        const token = localStorage.getItem('token');
        const headers = { 'Authorization': `Bearer ${token}` };
        let page = 1;
        let hasMore = true;
        let rows: MasterBid[] = [];
        let totalCount = 0;

        while (hasMore && !isCancelled) {
          const response = await fetch(
            getFullApiUrl(`data/relevant-bids?page=${page}&limit=100&include_expired=1`),
            { headers }
          );

          if (!response.ok) break;

          const payload = await response.json();
          if (!payload.success) break;

          const pageRows = Array.isArray(payload.data) ? payload.data.map(mapApiRowToMasterBid) : [];
          rows = [...rows, ...pageRows];
          totalCount = Number(payload.count || 0);
          hasMore = rows.length < totalCount;
          page += 1;
        }

        if (!isCancelled) {
          setExpiredRelevantData(rows);
          setExpiredRelevantCount(totalCount || rows.length);
        }
      } catch (error) {
        console.error('Failed to load expired relevant bids:', error);
        if (!isCancelled) {
          setExpiredRelevantData([]);
          setExpiredRelevantCount(0);
        }
      } finally {
        // no-op
      }
    };

    loadExpiredRelevantBids();

    return () => {
      isCancelled = true;
    };
  }, [isExpiredStatusSelected, data]);

  const handleDownloadDocument = async () => {
    if (!currentDocumentUrl) return;
    
    try {
      // Actual download functionality
      const link = document.createElement('a');
      link.href = currentDocumentUrl;
      link.download = currentDocumentName || 'document';
      link.target = '_blank';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (error) {
      console.error('Error downloading document:', error);
      // Fallback to opening in new tab
      window.open(currentDocumentUrl, '_blank');
    }
  };

  const handleOpenInBrowser = async () => {
    if (!currentDocumentUrl) return;
    
    try {
      window.open(currentDocumentUrl, '_blank');
    } catch (error) {
      console.error('Error opening document in browser:', error);
      // Fallback to download
      const link = document.createElement('a');
      link.href = currentDocumentUrl;
      link.download = currentDocumentName || 'document';
      link.target = '_blank';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    }
  };

  // Effect to handle expandedBidNo prop changes
  useEffect(() => {
    if (expandedBidNo) {
      // Set the search query to the bid number
      setSearchQuery(expandedBidNo);
      
      // Find the bid in the data and expand it after a brief delay to ensure the search has been processed
      setTimeout(() => {
        const index = sourceData.findIndex(bid => bid.bidNo === expandedBidNo);
        if (index !== -1) {
          // Set expanded row with the proper format (bidNo-index)
          setExpandedRow(`${expandedBidNo}-${index}`);
        }
      }, 300); // Small delay to ensure search/filtering is complete
    }
  }, [expandedBidNo, sourceData, setSearchQuery]);

  // Effect to load state-city mapping from database
  useEffect(() => {
    const loadStateCityMap = async () => {
      try {
        const token = localStorage.getItem('token');
        const response = await fetch(getFullApiUrl('contracts/states-cities'), {
          headers: { 'Authorization': `Bearer ${token}` }
        });
        const result = await response.json();
        if (result.success) {
          const map: Record<string, string[]> = result.data;
          setStateCityMap(map);
          setAvailableStates(Object.keys(map));
        } else {
          console.error('Error loading state-city mapping:', result);
        }
      } catch (error) {
        console.error('Error loading state-city mapping:', error);
      }
    };

    if (!stateCityMap) {
      loadStateCityMap();
    }
  }, [stateCityMap]);

  useEffect(() => {
    const loadFavoriteIds = async () => {
      try {
        const token = localStorage.getItem('token');
        const response = await fetch(getFullApiUrl('favorites/ids'), {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok) return;
        const payload = await response.json();
        const rows = Array.isArray(payload?.data) ? payload.data : [];
        setFavoriteBidNos(new Set(rows.map((r: any) => String(r.bid_no || '')).filter(Boolean)));
      } catch (_e) {
        // no-op
      }
    };

    loadFavoriteIds();
  }, []);

  const toggleFavorite = async (bidNo: string) => {
    const normalizedBidNo = String(bidNo || '').trim();
    if (!normalizedBidNo) return;

    const isFavorite = favoriteBidNos.has(normalizedBidNo);
    const method = isFavorite ? 'DELETE' : 'POST';
    const token = localStorage.getItem('token');

    try {
      const response = await fetch(getFullApiUrl(`favorites/by-bid-no/${encodeURIComponent(normalizedBidNo)}`), {
        method,
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) return;

      setFavoriteBidNos((prev) => {
        const next = new Set(prev);
        if (isFavorite) {
          next.delete(normalizedBidNo);
        } else {
          next.add(normalizedBidNo);
        }
        return next;
      });
    } catch (_e) {
      // no-op
    }
  };

  const openAiAnalysis = async (bid: MasterBid) => {
    const bidNo = String(bid.bidNo || '').trim();
    if (!bidNo) return;

    setAiAnalysisVisible(true);
    setAiAnalysisLoading(true);
    setAiAnalysisBidNo(bidNo);
    setAiAnalysisText('');
    setAiAnalysisError('');

    try {
      const token = localStorage.getItem('token');
      const response = await fetch(getFullApiUrl(`bid-ai-analysis/${encodeURIComponent(bidNo)}`), {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      });
      const payload = await response.json();
      if (!response.ok || !payload?.success) {
        const message = payload?.detail || payload?.error || `Failed (${response.status})`;
        throw new Error(message);
      }
      setAiAnalysisText(String(payload?.data?.analysis || 'No analysis received.'));
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to generate analysis';
      setAiAnalysisError(message);
    } finally {
      setAiAnalysisLoading(false);
    }
  };

  const closeAiAnalysis = () => {
    setAiAnalysisVisible(false);
    setAiAnalysisLoading(false);
    setAiAnalysisBidNo('');
    setAiAnalysisText('');
    setAiAnalysisError('');
  };

  const aiAnalysisSections = useMemo(() => {
    const text = String(aiAnalysisText || '').replace(/\r\n/g, '\n').trim();
    if (!text) return [] as Array<{ title: string; content: string }>;

    const lines = text.split('\n');
    const sections: Array<{ title: string; content: string }> = [];
    let currentTitle = 'Analysis';
    let currentContent: string[] = [];

    const flush = () => {
      const content = currentContent.join('\n').trim();
      if (content) {
        sections.push({ title: currentTitle, content });
      }
    };

    for (const rawLine of lines) {
      const line = rawLine.trimEnd();
      const headerMatch = line.match(/^([A-Z][A-Z\s]+):\s*$/);
      if (headerMatch) {
        flush();
        currentTitle = headerMatch[1].trim();
        currentContent = [];
      } else {
        currentContent.push(line);
      }
    }

    flush();
    return sections;
  }, [aiAnalysisText]);

  const parseAdditionalLinks = (raw?: string | null) => {
    if (!raw) return [];
    return raw
      .split(';')
      .map((s) => s.trim())
      .filter(Boolean);
  };

  const parseBooleanLike = (value: unknown): boolean | null => {
    if (value === null || value === undefined || value === '') return null;
    if (typeof value === 'boolean') return value;
    const v = String(value).trim().toLowerCase();
    if (['true', '1', 'yes', 'y'].includes(v)) return true;
    if (['false', '0', 'no', 'n'].includes(v)) return false;
    return null;
  };

  useEffect(() => {
    const loadCompanyProfile = async () => {
      try {
        const token = localStorage.getItem('token');
        if (!token) return;
        const response = await fetch(getFullApiUrl('company-profile'), {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok) return;
        const payload = await response.json();
        const profile = payload?.data || {};
        setCompanyProfile({
          minAvgAnnualTurnover3y: profile.min_avg_annual_turnover_3y ?? null,
          oemAvgTurnover3y: profile.oem_avg_turnover_3y ?? null,
          yearsOfExperience: profile.years_of_experience ?? null,
          isGovernmentSeller: parseBooleanLike(profile.is_government_seller),
        });
      } catch {
        // ignore
      }
    };
    void loadCompanyProfile();
  }, []);

  const toNumber = (value: string | number | null | undefined) => {
    if (value === null || value === undefined) return null;
    if (typeof value === 'number') return Number.isFinite(value) ? value : null;
    const cleaned = value.toString().replace(/,/g, '');
    const match = cleaned.match(/(\d+(\.\d+)?)/);
    return match ? Number(match[1]) : null;
  };

  const parseTurnoverToLakh = (value: string | number | null | undefined) => {
    const n = toNumber(value);
    if (n === null) return null;
    if (typeof value === 'string') {
      const v = value.toLowerCase();
      if (v.includes('crore') || v.includes('cr')) return n * 100;
      if (v.includes('lakh') || v.includes('lac') || v.includes('l ')) return n;
    }
    return n;
  };

  const parseYears = (value: string | number | null | undefined) => {
    const n = toNumber(value);
    return n === null ? null : n;
  };

  const parseDateLike = (value: string | null | undefined): Date | null => {
    const raw = String(value || '').trim();
    if (!raw || raw === 'N/A') return null;

    const normalized = raw.split('T')[0].split(' ')[0];
    if (/^\d{4}-\d{2}-\d{2}$/.test(normalized)) {
      const [year, month, day] = normalized.split('-').map(Number);
      return new Date(year, month - 1, day);
    }
    if (/^\d{2}-\d{2}-\d{4}$/.test(normalized)) {
      const [day, month, year] = normalized.split('-').map(Number);
      return new Date(year, month - 1, day);
    }

    const parsed = new Date(raw);
    return Number.isNaN(parsed.getTime()) ? null : parsed;
  };

  const matchesDateRange = (value: string | null | undefined, from: string, to: string) => {
    if (!from && !to) return true;
    const parsed = parseDateLike(value);
    if (!parsed) return false;

    const fromDate = from ? new Date(`${from}T00:00:00`) : null;
    const toDate = to ? new Date(`${to}T23:59:59`) : null;

    if (fromDate && parsed < fromDate) return false;
    if (toDate && parsed > toDate) return false;
    return true;
  };

  const matchesExactDate = (value: string | null | undefined, selected: string) => {
    if (!selected) return true;
    const parsed = parseDateLike(value);
    if (!parsed) return false;
    const target = parseDateLike(selected);
    if (!target) return false;
    return parsed.toDateString() === target.toDateString();
  };

  const matchesYesNo = (value: string | null | undefined, selected: string) => {
    if (!selected) return true;
    const normalized = String(value || '').trim().toLowerCase();
    if (!normalized) return false;
    if (selected === 'yes') return normalized.startsWith('yes');
    if (selected === 'no') return normalized.startsWith('no');
    return true;
  };

  const normalizeAmount = (value: string | number | null | undefined) => {
    const parsed = toNumber(value);
    return parsed === null ? null : parsed;
  };

  const isGovernmentRestrictedBid = (value: unknown): boolean => {
    const text = String(value || '').trim().toLowerCase();
    return text.startsWith('yes');
  };



  const getBidMatchedKeywords = (bid: MasterBid): string[] => {
    const fromMapped = (bid.matchedKeywords || []).map((k) => String(k || '').trim()).filter(Boolean);
    if (fromMapped.length > 0) {
      return Array.from(new Set(fromMapped));
    }
    const fallback = String(bid.keyword || '').trim();
    return fallback ? [fallback] : [];
  };

  const getDisplayKeywords = (bid: MasterBid): string[] => {
    const scanKeyword = String(bid.keyword || '').trim();
    const matched = getBidMatchedKeywords(bid);
    const combined = scanKeyword ? [scanKeyword, ...matched] : matched;
    return Array.from(new Set(combined.map((k) => k.trim()).filter(Boolean)));
  };

  const isSelectedKeyword = (keyword: string) =>
    keywordFilter.trim().length > 0 &&
    keyword.toLowerCase() === keywordFilter.trim().toLowerCase();

  const isScanKeyword = (bid: MasterBid, keyword: string) =>
    keyword.toLowerCase() === String(bid.keyword || '').trim().toLowerCase();

  const getBidStatusLabel = (bid: MasterBid) => {
    const status = (bid as any).bidStatus || '';
    if (status === 'Extended') {
      const count = Number((bid as any).extensionCount || 0);
      return `Extended : ${count} Times`;
    }
    return status;
  };

  const clearAnalyticsFilters = () => {
    setSearchQuery('');
    setKeywordFilter('');
    setStatusFilter('');
    setStateFilter('');
    setMinistryFilter('');
    setDepartmentFilter('');
    setOrganisationFilter('');
    setCategoryFilter('');
    setPublishDateFilter('');
    setEndDateFilter('');
    setEmdMinFilter('');
    setEmdMaxFilter('');
    setEstimatedValueMinFilter('');
    setEstimatedValueMaxFilter('');
    setTurnoverMinFilter('');
    setTurnoverMaxFilter('');
    setMseRelaxationFilter('');
    setStartupRelaxationFilter('');
    setExperienceMinFilter('');
    setExperienceMaxFilter('');
    setClosingSoonFilter(false);
    setFitToProfileFilter(false);
    setInternalBoqActiveFilter(initialBoqActive ?? true);
    setHasUserChangedBoqFilter(false);
    setCurrentPage(1);
    setExpandedRow(null);
    setContractInsightVisible(null);
  };

  const activeFilterCount = [
    searchQuery,
    keywordFilter,
    getStatusFilter(),
    stateFilter,
    ministryFilter,
    departmentFilter,
    organisationFilter,
    categoryFilter,
    publishDateFilter,
    endDateFilter,
    emdMinFilter,
    emdMaxFilter,
    estimatedValueMinFilter,
    estimatedValueMaxFilter,
    turnoverMinFilter,
    turnoverMaxFilter,
    mseRelaxationFilter,
    startupRelaxationFilter,
    experienceMinFilter,
    experienceMaxFilter,
  ].filter((value) => String(value || '').trim()).length + (boqActiveFilter ? 1 : 0) + (fitToProfileFilter ? 1 : 0) + (closingSoonFilter ? 1 : 0);

  // Get unique keywords for the filter dropdown
  const uniqueKeywords = useMemo(() => {
    const keywords = new Set(
      sourceData.flatMap((bid) => getBidMatchedKeywords(bid))
    );
    return Array.from(keywords).filter(kw => kw && kw.trim() !== '');
  }, [sourceData]);

  const uniqueMinistries = useMemo(
    () => Array.from(new Set(sourceData.map((bid) => bid.ministryStateName).filter(Boolean))).filter((v) => v !== 'N/A'),
    [sourceData]
  );
  const uniqueDepartments = useMemo(
    () => Array.from(new Set(sourceData.map((bid) => bid.departmentName).filter(Boolean))).filter((v) => v !== 'N/A'),
    [sourceData]
  );
  const uniqueOrganisations = useMemo(
    () => Array.from(new Set(sourceData.map((bid) => bid.organisationName).filter(Boolean))).filter((v) => v !== 'N/A'),
    [sourceData]
  );
  const uniqueCategories = useMemo(
    () => Array.from(new Set(sourceData.map((bid) => bid.itemCategory).filter(Boolean))).filter((v) => v !== 'N/A'),
    [sourceData]
  );

  // Fetch contract data for a specific bid
  const fetchContractData = async (bidNo: string) => {
    if (contractInsightLoading[bidNo]) return;

    setContractInsightLoading(prev => ({ ...prev, [bidNo]: true }));
    
    try {
      // Find the specific bid in the data to get its categories
      const bid = sourceData.find(b => b.bidNo === bidNo);
      
      if (!bid) {
        console.error(`Bid with number ${bidNo} not found in data`);
        return [];
      }
      
      // Prepare the categories from the bid data
      const categories = [];
      
      // Add categories in priority order following the logic from the API
      // Priority 1: Use "Relevant Categories selected for notification" if not empty
      if (bid.relevantCategories && bid.relevantCategories !== 'N/A' && bid.relevantCategories.trim() !== '' && bid.relevantCategories.toLowerCase() !== 'nan') {
        // Split by semicolon or comma if multiple categories exist
        const splitCategories = bid.relevantCategories.split(/[;,]/).map(cat => cat.trim()).filter(cat => cat);
        categories.push(...splitCategories);
      }
      // Priority 2: Use "Searched Result generated in GeMARPTS" if not empty
      else if (bid.searchedResult && bid.searchedResult !== 'N/A' && bid.searchedResult.trim() !== '' && bid.searchedResult.toLowerCase() !== 'nan') {
        categories.push(bid.searchedResult.trim());
      }
      // Priority 3: Use "Item Category"
      else {
        if (bid.itemCategory && bid.itemCategory !== 'N/A' && bid.itemCategory.trim() !== '' && bid.itemCategory.toLowerCase() !== 'nan') {
          // If Item Category contains comma-separated values, split them safely
          if (bid.itemCategory.includes(',')) {
            const splitCategories = bid.itemCategory.split(',').map(cat => cat.trim()).filter(cat => cat);
            categories.push(...splitCategories);
          } else {
            categories.push(bid.itemCategory.trim());
          }
        }
      }
      
      // Remove duplicates while preserving order
      const uniqueCategories = [...new Set(categories)];
      
      // If no categories found, return empty array
      if (uniqueCategories.length === 0) {
        console.warn(`No categories found for bid ${bidNo}`);
        return [];
      }
      
      // Store the search categories for this bid
      setContractSearchCategories(prev => ({
        ...prev,
        [bidNo]: uniqueCategories
      }));
      
      // Call the actual API endpoint
      const token = localStorage.getItem('token');
      const response = await fetch(getFullApiUrl('contracts/insights'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          token: token || undefined,
          bid_numbers: [bidNo],
          bid_categories: uniqueCategories
        })
      });
      
      if (!response.ok) {
        throw new Error(`Failed to fetch contract data: ${response.status} ${response.statusText}`);
      }
      
      const responseBody = await response.text();
      
      // Attempt to parse the response as JSON
      let apiData;
      try {
        apiData = JSON.parse(responseBody);
      } catch (parseError) {
        console.error('Error parsing JSON response:', parseError);
        console.log('Response body:', responseBody.substring(0, 200)); // Log first 200 chars
        throw new Error('Invalid JSON response from server');
      }
      
      // Transform the API response to our ContractData format
      const allContractData: ContractData[] = [];
      
      Object.entries(apiData).forEach(([category, categoryData]: [string, any]) => {
        if (categoryData && categoryData.contracts && Array.isArray(categoryData.contracts)) {
          const contracts = categoryData.contracts;
          
          contracts.forEach(contract => {
            allContractData.push({
              contract_no: contract.organisation || '',
              contract_date: contract.contract_date || '',
              item_title: contract.item_title || contract.organisation || '',
              brand: contract.brand || '',
              model: contract.model || '',
              quantity: contract.quantity || 1,
              total_value: contract.unit_price * (contract.quantity || 1),
              unit_price: contract.unit_price || 0
            });
          });
        }
      });
      
      return allContractData;
      
    } catch (error) {
      console.error('Error fetching contract data:', error);
      // Re-throw so the calling function can handle it
      throw error;
    } finally {
      setContractInsightLoading(prev => ({ ...prev, [bidNo]: false }));
    }
  };

  // Calculate contract statistics
  const calculateContractStats = (contracts: ContractData[]) => {
    if (!contracts || contracts.length === 0) return null;
    
    const unitPrices = contracts.map(c => c.unit_price).filter(p => !isNaN(p) && p > 0);
    if (unitPrices.length === 0) return null;
    
    const lowest = Math.min(...unitPrices);
    const highest = Math.max(...unitPrices);
    const average = unitPrices.reduce((sum, price) => sum + price, 0) / unitPrices.length;
    
    return {
      lowest,
      highest,
      average
    };
  };

  // Handle "View Contract Price History" button click
  const handleViewContractHistory = async (bidNo: string) => {
    const isCurrentlyVisible = contractInsightVisible === bidNo;
    
    if (isCurrentlyVisible) {
      // Close the contract history
      setContractInsightVisible(null);
    } else {
      // Open the contract history for this bid
      setContractInsightVisible(bidNo);
      if (!contractInsightLoading[bidNo]) {
        try {
          const data = await fetchContractData(bidNo);
          // Always update the contract data, even if empty
          setContractData(prev => ({
            ...prev,
            [bidNo]: data || []
          }));
        } catch (error) {
          console.error('Error in handleViewContractHistory:', error);
          // Set an empty array to indicate that loading is done
          setContractData(prev => ({
            ...prev,
            [bidNo]: []
          }));
        }
      }
    }
  };

  const sortedAndFilteredData = useMemo(() => {
    let filtered = [...sourceData];
    const activeStatusFilter = getStatusFilter().trim();
    
    // Apply keyword filter
    if (keywordFilter.trim()) {
      const selectedKeyword = keywordFilter.toLowerCase();
      filtered = filtered.filter((bid) =>
        getBidMatchedKeywords(bid).some((kw) => kw.toLowerCase() === selectedKeyword)
      );
    }
    
    // Apply status filter
    if (activeStatusFilter) {
      filtered = filtered.filter(bid => {
        const bidStatus = (bid as any).bidStatus || '';
        return bidStatus.toLowerCase().includes(activeStatusFilter.toLowerCase());
      });
    }
    
    // Apply BOQ Active filter
    if (boqActiveFilter) {
      filtered = filtered.filter(bid => {
        // Filter for bids where BOQ Detail Document has a URL (indicating it's a BOQ bid)
        const boqDetailDocument = bid.boqDetailDocument || '';
        // A BOQ bid is identified by having a URL in the boq_detail_document field
        // Exclude 'N/A', empty strings, null, or 'nan'
        return boqDetailDocument && 
               boqDetailDocument !== 'N/A' && 
               boqDetailDocument.trim() !== '' && 
               boqDetailDocument !== null && 
               boqDetailDocument.toLowerCase() !== 'nan';
      });
    } else {
      // When BOQ Active is not checked, show only non-BOQ bids
      filtered = filtered.filter(bid => {
        // Filter for bids where BOQ Detail Document does not have a URL
        const boqDetailDocument = bid.boqDetailDocument || '';
        // Return true if the boqDetailDocument is empty, 'N/A', or just whitespace
        const isNotBoq = !(boqDetailDocument && 
                         boqDetailDocument !== 'N/A' && 
                         boqDetailDocument.trim() !== '' && 
                         boqDetailDocument !== null && 
                         boqDetailDocument.toLowerCase() !== 'nan');
        return isNotBoq;
      });
    }
    
    // Apply BOQ/fit filters and image-style advanced filters
    if (closingSoonFilter) {
      const today = new Date();
      today.setHours(0, 0, 0, 0);
      const nextThreeDays = new Date(today);
      nextThreeDays.setDate(today.getDate() + 3);
      filtered = filtered.filter((bid) => {
        const parsed = parseDateLike(bid.bidEndDateTime || bid.endDate || null);
        if (!parsed) return false;
        const bidStatus = (bid as any).bidStatus || '';
        if (String(bidStatus).toLowerCase() === 'expired') return false;
        return parsed >= today && parsed <= nextThreeDays;
      });
    }

    if (ministryFilter.trim()) {
      const selected = ministryFilter.toLowerCase();
      filtered = filtered.filter((bid) => bid.ministryStateName.toLowerCase() === selected);
    }

    if (departmentFilter.trim()) {
      const selected = departmentFilter.toLowerCase();
      filtered = filtered.filter((bid) => bid.departmentName.toLowerCase() === selected);
    }

    if (organisationFilter.trim()) {
      const selected = organisationFilter.toLowerCase();
      filtered = filtered.filter((bid) => bid.organisationName.toLowerCase() === selected);
    }

    if (categoryFilter.trim()) {
      const selected = categoryFilter.toLowerCase();
      filtered = filtered.filter((bid) => bid.itemCategory.toLowerCase().includes(selected));
    }

    if (!boqActiveFilter) {
      filtered = filtered.filter((bid) => {
        const boqDetailDocument = bid.boqDetailDocument || '';
        return !(boqDetailDocument && boqDetailDocument !== 'N/A' && boqDetailDocument.trim() !== '' && boqDetailDocument !== null && boqDetailDocument.toLowerCase() !== 'nan');
      });
    }

    if (publishDateFilter) {
      filtered = filtered.filter((bid) =>
        matchesExactDate(bid.bidStartDate || bid.createdDate || '', publishDateFilter)
      );
    }

    if (endDateFilter) {
      filtered = filtered.filter((bid) => matchesExactDate(bid.bidEndDateTime || bid.endDate || '', endDateFilter));
    }

    if (emdMinFilter || emdMaxFilter) {
      const min = emdMinFilter ? normalizeAmount(emdMinFilter) : null;
      const max = emdMaxFilter ? normalizeAmount(emdMaxFilter) : null;
      filtered = filtered.filter((bid) => {
        const value = normalizeAmount(bid.emdAmount);
        if (value === null) return false;
        if (min !== null && value < min) return false;
        if (max !== null && value > max) return false;
        return true;
      });
    }

    if (estimatedValueMinFilter || estimatedValueMaxFilter) {
      const min = estimatedValueMinFilter ? normalizeAmount(estimatedValueMinFilter) : null;
      const max = estimatedValueMaxFilter ? normalizeAmount(estimatedValueMaxFilter) : null;
      filtered = filtered.filter((bid) => {
        const value = normalizeAmount(bid.estimatedBidValue);
        if (value === null) return false;
        if (min !== null && value < min) return false;
        if (max !== null && value > max) return false;
        return true;
      });
    }

    if (turnoverMinFilter || turnoverMaxFilter) {
      const min = turnoverMinFilter ? normalizeAmount(turnoverMinFilter) : null;
      const max = turnoverMaxFilter ? normalizeAmount(turnoverMaxFilter) : null;
      filtered = filtered.filter((bid) => {
        const reqMin = parseTurnoverToLakh(bid.minAnnualTurnover);
        const reqOem = parseTurnoverToLakh(bid.oemAnnualTurnover);
        const value = reqMin ?? reqOem;
        if (value === null) return false;
        if (min !== null && value < min) return false;
        if (max !== null && value > max) return false;
        return true;
      });
    }

    if (mseRelaxationFilter.trim()) {
      filtered = filtered.filter((bid) => matchesYesNo(bid.mseRelaxation, mseRelaxationFilter));
    }

    if (startupRelaxationFilter.trim()) {
      filtered = filtered.filter((bid) => matchesYesNo(bid.startupRelaxation, startupRelaxationFilter));
    }

    if (experienceMinFilter || experienceMaxFilter) {
      const min = experienceMinFilter ? normalizeAmount(experienceMinFilter) : null;
      const max = experienceMaxFilter ? normalizeAmount(experienceMaxFilter) : null;
      filtered = filtered.filter((bid) => {
        const value = parseYears(bid.yearsExperience);
        if (value === null) return false;
        if (min !== null && value < min) return false;
        if (max !== null && value > max) return false;
        return true;
      });
    }

    // Apply "Fit to Company Profile" filter (turnover/experience)
    if (fitToProfileFilter && companyProfile) {
      const companyMin = toNumber(companyProfile.minAvgAnnualTurnover3y);
      const companyOem = toNumber(companyProfile.oemAvgTurnover3y);
      const companyYears = toNumber(companyProfile.yearsOfExperience);

      const meetsRequirement = (required: number | null, companyValue: number | null) => {
        if (required === null) return true;
        if (companyValue === null) return false;
        return companyValue >= required;
      };

      filtered = filtered.filter(bid => {
        const reqMin = parseTurnoverToLakh(bid.minAnnualTurnover);
        const reqOem = parseTurnoverToLakh(bid.oemAnnualTurnover);
        const reqYears = parseYears(bid.yearsExperience);

        return (
          meetsRequirement(reqMin, companyMin) &&
          meetsRequirement(reqOem, companyOem) &&
          meetsRequirement(reqYears, companyYears)
        );
      });
    }

    // Company profile rule: non-government sellers should not see
    // bids restricted to government sellers.
    if (companyProfile?.isGovernmentSeller === false) {
      filtered = filtered.filter(
        (bid) => !isGovernmentRestrictedBid((bid as any).participationRestrictedToGovernmentSeller)
      );
    }
    
    // Apply search filter
    if (searchQuery.trim()) {
      const query = searchQuery.toLowerCase();
      filtered = filtered.filter(
        (bid) =>
          bid.bidNo.toLowerCase().includes(query) ||
          bid.keyword.toLowerCase().includes(query) ||
          getBidMatchedKeywords(bid).some((kw) => kw.toLowerCase().includes(query)) ||
          bid.ministryStateName.toLowerCase().includes(query) ||
          bid.organisationName.toLowerCase().includes(query) ||
          bid.itemCategory.toLowerCase().includes(query) ||
          bid.consigneeCity?.toLowerCase().includes(query) ||
          bid.officeName?.toLowerCase().includes(query)
      );
      if (!activeStatusFilter || activeStatusFilter.toLowerCase() !== 'expired') {
        filtered = filtered.filter((bid) => (bid as any).bidStatus !== 'Expired');
      }
    }
    // Apply default filter to exclude expired bids unless status filter is active
    else if (!activeStatusFilter) {
      filtered = filtered.filter(bid => {
        const bidStatus = (bid as any).bidStatus;
        return bidStatus !== 'Expired';
      });
    }
    
    // Apply sorting
    if (sortConfig !== null) {
      filtered = [...filtered].sort((a, b) => {
        // Special handling for score field
        if (sortConfig.key === 'score') {
          const aScore = typeof a.score === 'number' ? a.score : 0;
          const bScore = typeof b.score === 'number' ? b.score : 0;
          const comparison = aScore - bScore;
          return sortConfig.direction === 'asc' ? comparison : -comparison;
        }
        
        const aValue = a[sortConfig.key];
        const bValue = b[sortConfig.key];
        
        // Handle 'N/A' values by always putting them at the end
        const isA_NA = (aValue === 'N/A' || aValue === null || aValue === undefined || (typeof aValue === 'string' && aValue.trim() === ''));
        const isB_NA = (bValue === 'N/A' || bValue === null || bValue === undefined || (typeof bValue === 'string' && bValue.trim() === ''));
        
        if (isA_NA && !isB_NA) return 1; // Always put A (N/A) after B (not N/A)
        if (isB_NA && !isA_NA) return -1; // Always put B (N/A) after A (not N/A)
        if (isA_NA && isB_NA) return 0; // Both are N/A, equal
        
        // Determine the type of comparison to use
        let comparison = 0;
        
        // Check if both values look like dates (DD-MM-YYYY format)
        const datePattern = /^\d{2}-\d{2}-\d{4}$/;
        if (datePattern.test(String(aValue)) && datePattern.test(String(bValue))) {
          // Parse dates and compare them
          const [aDay, aMonth, aYear] = String(aValue).split('-').map(Number);
          const [bDay, bMonth, bYear] = String(bValue).split('-').map(Number);
          
          const aDate = new Date(aYear, aMonth - 1, aDay);
          const bDate = new Date(bYear, bMonth - 1, bDay);
          
          comparison = aDate.getTime() - bDate.getTime();
        }
        // Check if both values are numeric
        else if (!isNaN(Number(aValue)) && !isNaN(Number(bValue))) {
          comparison = Number(aValue) - Number(bValue);
        }
        // Default: string comparison
        else {
          const aStr = String(aValue).toLowerCase();
          const bStr = String(bValue).toLowerCase();
          
          if (aStr < bStr) comparison = -1;
          else if (aStr > bStr) comparison = 1;
          else comparison = 0;
        }
        
        // Apply direction
        return sortConfig.direction === 'asc' ? comparison : -comparison;
      });
    }
    
    return filtered;
  }, [
    sourceData,
    searchQuery,
    keywordFilter,
    getStatusFilter,
    boqActiveFilter,
    fitToProfileFilter,
    companyProfile,
    stateFilter,
    ministryFilter,
    departmentFilter,
    organisationFilter,
    categoryFilter,
    publishDateFilter,
    endDateFilter,
    emdMinFilter,
    emdMaxFilter,
    estimatedValueMinFilter,
    estimatedValueMaxFilter,
    turnoverMinFilter,
    turnoverMaxFilter,
    mseRelaxationFilter,
    startupRelaxationFilter,
    experienceMinFilter,
    experienceMaxFilter,
    closingSoonFilter,
    sortConfig
  ]);

  // Apply state filter separately
  const filteredData = useMemo(() => {
    if (stateFilter.trim() && stateCityMap) {
      const citiesInState = stateCityMap[stateFilter.toUpperCase()] || [];
      return sortedAndFilteredData.filter(bid => {
        const consigneeCity = (bid.consigneeCity || '').toUpperCase().trim();
        // Check if the consignee city matches any city in the selected state
        const isCityInState = citiesInState.some(city => city.toUpperCase() === consigneeCity);
        return isCityInState;
      });
    }
    return sortedAndFilteredData;
  }, [sortedAndFilteredData, stateFilter, stateCityMap]);

  const totalPages = Math.ceil(filteredData.length / ITEMS_PER_PAGE);
  const paginatedData = filteredData.slice(
    (currentPage - 1) * ITEMS_PER_PAGE,
    currentPage * ITEMS_PER_PAGE
  );

  const handlePageChange = (page: number) => {
    setCurrentPage(Math.max(1, Math.min(page, totalPages)));
    setExpandedRow(null);
    setContractInsightVisible(null);
  };

  const toggleRow = (bidNo: string) => {
    setExpandedRow(expandedRow === bidNo ? null : bidNo);
    // Clear the expandedBidNo when user manually toggles a row
    if (expandedBidNo) {
      // We could reset expandedBidNo here if needed
    }
  };

  const openMobileDetailModal = (bid: MasterBid) => {
    setExpandedRow(null);
    setMobileDetailBid(bid);
  };

  const closeMobileDetailModal = () => {
    setMobileDetailBid(null);
    setContractInsightVisible(null);
  };

  const resetInteractiveState = () => {
    setCurrentPage(1);
    setExpandedRow(null);
    setContractInsightVisible(null);
  };

  const resetPageOnly = () => {
    setCurrentPage(1);
  };

  const updateWithInteractionReset = <T,>(setter: Dispatch<SetStateAction<T>>, value: T) => {
    setter(value);
    resetInteractiveState();
  };

  const updateWithPageReset = <T,>(setter: Dispatch<SetStateAction<T>>, value: T) => {
    setter(value);
    resetPageOnly();
  };

  const renderFavoriteButton = (bidNo: string, stopPropagation = false) => (
    <button
      type="button"
      onClick={(e) => {
        if (stopPropagation) {
          e.stopPropagation();
        }
        toggleFavorite(bidNo);
      }}
      className="inline-flex h-7 w-7 items-center justify-center rounded-full border border-border hover:bg-accent"
      aria-label={favoriteBidNos.has(bidNo) ? 'Remove from favorites' : 'Add to favorites'}
      title={favoriteBidNos.has(bidNo) ? 'Remove from favorites' : 'Add to favorites'}
    >
      <Star className={`h-4 w-4 ${favoriteBidNos.has(bidNo) ? 'fill-yellow-400 text-yellow-500' : 'text-muted-foreground'}`} />
    </button>
  );

  const renderKeywordChips = (bid: MasterBid, keyPrefix: string) => (
    <>
      {getDisplayKeywords(bid).map((kw) => (
        <span
          key={`${keyPrefix}-${bid.bidNo}-${kw}`}
          className={`inline-flex items-center px-2 py-0.5 text-xs rounded-full font-medium ${
            isSelectedKeyword(kw) || isScanKeyword(bid, kw)
              ? 'bg-primary text-primary-foreground ring-1 ring-primary/40'
              : 'bg-primary/10 text-primary'
          }`}
        >
          {kw}
        </span>
      ))}
    </>
  );

  const renderBidStatusBadge = (bid: MasterBid, tone: 'desktop' | 'mobile') => {
    const bidStatus = (bid as any).bidStatus;
    if (!bidStatus) return null;

    const statusClass =
      bidStatus === 'Expired'
        ? 'bg-destructive/10 text-destructive'
        : bidStatus === 'Extended'
          ? 'bg-warning/10 text-warning'
          : bidStatus === 'New'
            ? tone === 'desktop'
              ? 'bg-success/10 text-success'
              : 'bg-primary/10 text-primary'
            : 'bg-muted text-muted-foreground transition-theme';

    return (
      <span className={`inline-flex items-center px-2 py-0.5 text-xs rounded-full font-medium ${statusClass}`}>
        {getBidStatusLabel(bid)}
      </span>
    );
  };

  const renderVerificationBadge = (status: string | undefined) => (
    <span className={`inline-flex items-center px-2 py-0.5 text-xs rounded-full font-medium ${
      status === 'Verified' ? 'status-verified' :
      status === 'Pending Verification' ? 'status-pending' :
      'status-default'
    }`}>
      {formatValue(status)}
    </span>
  );

  const renderPreBidBadge = (detail: string | undefined, summary: string | null, block = false) => {
    if (!summary) return null;

    const Tag = block ? 'div' : 'span';
    return (
      <Tag
        className={`${block ? 'mt-1 ' : ''}inline-flex w-fit items-center rounded-full bg-orange-500 px-2 py-0.5 text-[11px] font-semibold text-white shadow-sm`}
        title={formatValue(detail)}
      >
        Pre-Bid: {summary}
      </Tag>
    );
  };

  const renderDocumentActions = (bid: MasterBid, variant: 'link' | 'button') => {
    const baseClass =
      variant === 'link'
        ? 'inline-flex items-center gap-1 text-primary hover:underline text-sm font-medium'
        : 'inline-flex items-center gap-2 px-4 py-2 bg-primary text-primary-foreground rounded-lg hover:bg-primary/90 transition-colors text-sm font-medium shadow-sm';
    const additionalLinks = parseAdditionalLinks(bid.additionalQualificationLinks);
    const atcUrl = getAtcDocumentUrl(bid.buyerAddedBidSpecificAtc);

    return (
      <div className="flex flex-wrap gap-3 pt-2">
        <button
          onClick={() => void openAiAnalysis(bid)}
          className="inline-flex items-center gap-1 text-primary hover:underline text-sm font-medium"
        >
          <Bot className="h-4 w-4" />
          AI Analysis
        </button>
        {bid.specificationDocument && (
          <button
            onClick={() => openDocumentViewer(bid.specificationDocument!, 'Specification Document')}
            className={baseClass}
          >
            <ExternalLink className="h-4 w-4" />
            View Specification
          </button>
        )}
        {bid.boqDetailDocument && (
          <button
            onClick={() => openDocumentViewer(bid.boqDetailDocument!, 'BOQ Details')}
            className={baseClass}
          >
            <ExternalLink className="h-4 w-4" />
            View BOQ Details
          </button>
        )}
        {additionalLinks.map((link, idx) => {
          const label = `Additional Doc ${idx + 1}`;
          const isUrl = /^https?:\/\//i.test(link);
          return (
            <button
              key={`${bid.bidNo}-add-${idx}`}
              onClick={() => {
                if (isUrl) openDocumentViewer(link, label);
              }}
              className={`${baseClass} ${!isUrl ? 'opacity-70 cursor-not-allowed' : ''}`}
              title={link}
            >
              <ExternalLink className="h-4 w-4" />
              {label}
            </button>
          );
        })}
        {atcUrl ? (
          <button
            onClick={() => openDocumentViewer(atcUrl, 'ATC Document')}
            className={baseClass}
          >
            <ExternalLink className="h-4 w-4" />
            View ATC
          </button>
        ) : null}
        {bid.documentLink && (
          <button
            onClick={() => openDocumentViewer(bid.documentLink!, 'Bid Document')}
            className={baseClass}
          >
            <ExternalLink className="h-4 w-4" />
            View Document
          </button>
        )}
      </div>
    );
  };

  const handleSort = (key: keyof MasterBid | 'score') => {
    let direction: 'asc' | 'desc' = 'asc';
    if (sortConfig && sortConfig.key === key && sortConfig.direction === 'asc') {
      direction = 'desc';
    }
    setSortConfig({ key, direction });
  };

  const formatValue = (value: any) => {
    if (value === null || value === undefined || value === 'N/A' || (typeof value === 'string' && value.trim() === '')) return 'N/A';
    if (typeof value === 'string') return value;
    return String(value);
  };

  const getAtcDocumentUrl = (value: string | null | undefined): string | null => {
    if (!value) return null;
    const normalized = value.trim();
    if (normalized === '' || normalized === 'N/A' || normalized.toLowerCase() === 'nan') return null;

    const match = normalized.match(/https?:\/\/[^\s]+/i);
    return match ? match[0] : null;
  };

  const renderDateTime = (value: string | null | undefined) => {
    const formatted = formatValue(value);
    if (formatted === 'N/A') return <span>N/A</span>;

    const parts = formatted.split(' ');
    if (parts.length < 2) return <span>{formatted}</span>;

    const datePart = parts[0];
    const timePart = parts.slice(1).join(' ');
    return (
      <span className="inline-flex flex-col leading-tight">
        <span>{datePart}</span>
        <span>{timePart}</span>
      </span>
    );
  };

  const getDaysLeftLabel = (value: string | null | undefined) => {
    const raw = formatValue(value);
    if (!raw || raw === 'N/A') return null;

    const datePart = raw.split(' ')[0];
    const parts = datePart.split('-').map(Number);
    if (parts.length !== 3 || parts.some((part) => Number.isNaN(part))) return null;

    const [day, month, year] = parts;
    const deadline = new Date(year, month - 1, day, 23, 59, 59);
    if (Number.isNaN(deadline.getTime())) return null;

    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const diffDays = Math.ceil((deadline.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));

    return diffDays <= 0 ? 'Expired' : `${diffDays} Days Left`;
  };

  const getPreBidSummary = (value: string | null | undefined) => {
    const raw = String(value || '').trim();
    if (!raw || raw === 'N/A') return null;

    const normalized = raw.replace(/\r\n/g, '\n');
    const dateMatch = normalized.match(/\b(\d{2}-\d{2}-\d{4}\s+\d{2}:\d{2}:\d{2})\b/);
    if (dateMatch) return dateMatch[1];

    const lines = normalized
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean);

    const meaningfulLine = lines.find((line) => {
      const lower = line.toLowerCase();
      return (
        !lower.startsWith('pre-bid') &&
        !/^date and time\s*[-:]?$/i.test(line) &&
        !/^pre-bid venue\s*[-:]?$/i.test(line) &&
        !/^venue\s*[-:]?$/i.test(line)
      );
    });

    return meaningfulLine || 'Available';
  };

  const getSortIcon = (key: keyof MasterBid | 'score') => {
    if (!sortConfig || sortConfig.key !== key) {
      return <ArrowUpDown className="h-4 w-4 opacity-50" />;
    }
    return sortConfig.direction === 'asc' ? 
      <ChevronUp className="h-4 w-4 text-primary" /> : 
      <ChevronDown className="h-4 w-4 text-primary" />;
  };

  return (
    <div className="animate-fade-in space-y-5">
      {/* Premium Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-border transition-theme">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold text-foreground tracking-tight">Bid Intelligence</h1>
          <p className="text-sm text-muted-foreground">All critical bid details extracted from PDF — no download required</p>
        </div>
        <div className="flex flex-col items-start sm:items-end">
          <div className="text-2xl font-bold text-primary">
            {totalRecords.toLocaleString()}
          </div>
          <div className="text-xs text-muted-foreground mt-0.5">Total Records</div>
        </div>
      </div>

      {/* Premium Filter Bar */}
      <div className="bg-card rounded-xl border border-border p-4 shadow-sm transition-theme">
        <div className="flex flex-col gap-4">
          <div className="flex flex-col xl:flex-row xl:items-center gap-3">
            <div className="relative flex-1 min-w-0">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <input
                type="text"
                placeholder="Search by Bid No, Ministry, Organization, Item..."
                value={searchQuery}
                onChange={(e) => updateWithInteractionReset(setSearchQuery, e.target.value)}
                className="w-full pl-10 pr-4 py-2.5 text-sm border border-input bg-card text-foreground placeholder-muted-foreground rounded-lg focus:outline-none focus:ring-2 focus:ring-ring focus:border-ring transition-all duration-200 ease-out transition-theme"
              />
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <select
                value={keywordFilter}
                onChange={(e) => updateWithInteractionReset(setKeywordFilter, e.target.value)}
                className="w-full min-w-[160px] xl:w-[180px] text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
              >
                <option value="">All Keywords</option>
                {uniqueKeywords.map((keyword, index) => (
                  <option key={index} value={keyword}>{keyword}</option>
                ))}
              </select>

              <select
                value={stateFilter}
                onChange={(e) => updateWithInteractionReset(setStateFilter, e.target.value)}
                className="w-full min-w-[150px] xl:w-[170px] text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
              >
                <option value="">All States</option>
                {availableStates.map((state, index) => (
                  <option key={index} value={state}>{state}</option>
                ))}
              </select>

              <select
                value={getStatusFilter()}
                onChange={(e) => {
                  handleStatusFilterChange(e.target.value);
                  resetInteractiveState();
                }}
                className="w-full min-w-[140px] xl:w-[160px] text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
              >
                <option value="">All Status</option>
                <option value="Expired">Expired</option>
                <option value="Extended">Extended</option>
                <option value="New">New</option>
              </select>

              <button
                type="button"
                onClick={() => setShowAdvancedFilters((prev) => !prev)}
                className="inline-flex min-w-[140px] items-center justify-center gap-2 rounded-md border border-input bg-background px-3 py-2 text-sm font-medium text-foreground hover:bg-accent transition-colors"
              >
                {showAdvancedFilters ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                {showAdvancedFilters ? 'Hide Filters' : 'Show Filters'}
              </button>

              <button
                type="button"
                onClick={clearAnalyticsFilters}
                className="inline-flex min-w-[124px] items-center justify-center gap-2 rounded-md border border-input bg-background px-3 py-2 text-sm font-medium text-foreground hover:bg-accent transition-colors"
              >
                <X className="h-4 w-4" />
                Reset All
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-muted/40 px-3 py-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-medium text-foreground">Active Filters:</span>
              <span className="rounded-full bg-primary/10 px-2.5 py-1 text-xs font-semibold text-primary">
                {activeFilterCount}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-4">
              <label className="inline-flex items-center gap-2 text-sm text-foreground">
                <input
                  type="checkbox"
                  checked={boqActiveFilter}
                  onChange={(e) => {
                    setInternalBoqActiveFilter(e.target.checked);
                    setHasUserChangedBoqFilter(true);
                    resetInteractiveState();
                  }}
                  className="h-4 w-4 rounded border-input text-primary focus:ring-ring"
                />
                BOQ Available
              </label>
              <label className="inline-flex items-center gap-2 text-sm text-foreground">
                <input
                  type="checkbox"
                  checked={fitToProfileFilter}
                  onChange={(e) => updateWithInteractionReset(setFitToProfileFilter, e.target.checked)}
                  className="h-4 w-4 rounded border-input text-primary focus:ring-ring"
                />
                Fit To Company
              </label>
              <label className="inline-flex items-center gap-2 text-sm text-foreground">
                <input
                  type="checkbox"
                  checked={closingSoonFilter}
                  onChange={(e) => updateWithInteractionReset(setClosingSoonFilter, e.target.checked)}
                  className="h-4 w-4 rounded border-input text-primary focus:ring-ring"
                />
                Closing Soon
              </label>
            </div>
          </div>

          {showAdvancedFilters && (
            <div
              className="fixed inset-0 z-50 flex items-start justify-center bg-black/45 px-4 py-6 backdrop-blur-[2px]"
              onClick={() => setShowAdvancedFilters(false)}
            >
              <div
                className="mt-14 w-full max-w-5xl rounded-2xl border border-border bg-card shadow-2xl"
                onClick={(e) => e.stopPropagation()}
              >
                <div className="flex items-center justify-between border-b border-border px-5 py-4">
                  <div>
                    <h3 className="text-lg font-semibold text-foreground">Search filters</h3>
                    <p className="text-sm text-muted-foreground">Refine bids using quick filters and advanced criteria.</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowAdvancedFilters(false)}
                    className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-input bg-background text-foreground hover:bg-accent"
                    aria-label="Close filters"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>

                <div className="max-h-[70vh] overflow-y-auto p-5">
                  <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
                    <select
                      value={ministryFilter}
                      onChange={(e) => updateWithInteractionReset(setMinistryFilter, e.target.value)}
                      className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                    >
                      <option value="">All Ministries</option>
                      {uniqueMinistries.map((item, index) => (
                        <option key={index} value={item}>{item}</option>
                      ))}
                    </select>

                    <select
                      value={departmentFilter}
                      onChange={(e) => updateWithInteractionReset(setDepartmentFilter, e.target.value)}
                      className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                    >
                      <option value="">All Departments</option>
                      {uniqueDepartments.map((item, index) => (
                        <option key={index} value={item}>{item}</option>
                      ))}
                    </select>

                    <select
                      value={organisationFilter}
                      onChange={(e) => updateWithInteractionReset(setOrganisationFilter, e.target.value)}
                      className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                    >
                      <option value="">All Organizations</option>
                      {uniqueOrganisations.map((item, index) => (
                        <option key={index} value={item}>{item}</option>
                      ))}
                    </select>

                    <select
                      value={categoryFilter}
                      onChange={(e) => updateWithInteractionReset(setCategoryFilter, e.target.value)}
                      className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                    >
                      <option value="">All Categories</option>
                      {uniqueCategories.map((item, index) => (
                        <option key={index} value={item}>{item}</option>
                      ))}
                    </select>

                    <div className="space-y-1">
                      <div className="text-xs font-medium text-muted-foreground">Publish Date</div>
                      <input
                        type="date"
                        value={publishDateFilter}
                        onChange={(e) => updateWithPageReset(setPublishDateFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                        aria-label="Publish date"
                      />
                    </div>

                    <div className="space-y-1">
                      <div className="text-xs font-medium text-muted-foreground">End Date</div>
                      <input
                        type="date"
                        value={endDateFilter}
                        onChange={(e) => updateWithPageReset(setEndDateFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                        aria-label="End date"
                      />
                    </div>

                    <div className="space-y-1">
                      <div className="text-xs font-medium text-muted-foreground">MSE Relaxation</div>
                      <select
                        value={mseRelaxationFilter}
                        onChange={(e) => updateWithPageReset(setMseRelaxationFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                      >
                        <option value="">All</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </div>

                    <div className="space-y-1">
                      <div className="text-xs font-medium text-muted-foreground">Startup Relaxation</div>
                      <select
                        value={startupRelaxationFilter}
                        onChange={(e) => updateWithPageReset(setStartupRelaxationFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                      >
                        <option value="">All</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </div>

                    <div className="grid grid-cols-2 gap-2">
                      <input
                        type="number"
                        placeholder="EMD Min"
                        value={emdMinFilter}
                        onChange={(e) => updateWithPageReset(setEmdMinFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                      />
                      <input
                        type="number"
                        placeholder="EMD Max"
                        value={emdMaxFilter}
                        onChange={(e) => updateWithPageReset(setEmdMaxFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                      />
                    </div>

                    <div className="grid grid-cols-2 gap-2">
                      <input
                        type="number"
                        placeholder="Value Min"
                        value={estimatedValueMinFilter}
                        onChange={(e) => updateWithPageReset(setEstimatedValueMinFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                      />
                      <input
                        type="number"
                        placeholder="Value Max"
                        value={estimatedValueMaxFilter}
                        onChange={(e) => updateWithPageReset(setEstimatedValueMaxFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                      />
                    </div>

                    <div className="grid grid-cols-2 gap-2">
                      <input
                        type="number"
                        placeholder="Turnover Min"
                        value={turnoverMinFilter}
                        onChange={(e) => updateWithPageReset(setTurnoverMinFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                      />
                      <input
                        type="number"
                        placeholder="Turnover Max"
                        value={turnoverMaxFilter}
                        onChange={(e) => updateWithPageReset(setTurnoverMaxFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                      />
                    </div>

                    <div className="grid grid-cols-2 gap-2">
                      <input
                        type="number"
                        placeholder="Experience Min"
                        value={experienceMinFilter}
                        onChange={(e) => updateWithPageReset(setExperienceMinFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                      />
                      <input
                        type="number"
                        placeholder="Experience Max"
                        value={experienceMaxFilter}
                        onChange={(e) => updateWithPageReset(setExperienceMaxFilter, e.target.value)}
                        className="w-full text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
                      />
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Premium Analytics Table */}
      <div className="bg-card rounded-lg border border-border shadow-sm transition-theme">
        <div className="overflow-y-auto max-h-[calc(100vh-200px)]">
          <table className="hidden md:table w-full min-w-full">
            <thead className="bg-muted sticky top-0 z-10 transition-theme">
              <tr>
                <th className="w-12 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider"></th>
                <th 
                  className="w-32 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider cursor-pointer hover:bg-accent transition-colors transition-theme"
                  onClick={() => handleSort('extensionCount')}
                >
                  <div className="flex items-center gap-1">
                    GEM No
                    {getSortIcon('extensionCount')}
                  </div>
                </th>
                <th 
                  className="w-20 px-3 py-3 text-center text-xs font-medium text-muted-foreground uppercase tracking-wider cursor-pointer hover:bg-accent transition-colors transition-theme"
                  onClick={() => handleSort('score')}
                >
                  <div className="flex items-center justify-center gap-1">
                    Score
                    {getSortIcon('score')}
                  </div>
                </th>
                <th 
                  className="w-24 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider cursor-pointer hover:bg-accent transition-colors transition-theme"
                  onClick={() => handleSort('bidStartDate')}
                >
                  <div className="flex items-center gap-1">
                    Start
                    {getSortIcon('bidStartDate')}
                  </div>
                </th>
                <th 
                  className="w-24 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider cursor-pointer hover:bg-accent transition-colors transition-theme"
                  onClick={() => handleSort('endDate')}
                >
                  <div className="flex items-center gap-1">
                    End
                    {getSortIcon('endDate')}
                  </div>
                </th>
                <th 
                  className="w-20 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider cursor-pointer hover:bg-accent transition-colors transition-theme"
                  onClick={() => handleSort('ministryStateName')}
                >
                  <div className="flex items-center gap-1">
                    State
                    {getSortIcon('ministryStateName')}
                  </div>
                </th>
                <th 
                  className="w-24 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider cursor-pointer hover:bg-accent transition-colors transition-theme"
                  onClick={() => handleSort('organisationName')}
                >
                  <div className="flex items-center gap-1">
                    Organization
                    {getSortIcon('organisationName')}
                  </div>
                </th>
                <th 
                  className="w-20 px-3 py-3 text-center text-xs font-medium text-muted-foreground uppercase tracking-wider cursor-pointer hover:bg-accent transition-colors transition-theme"
                  onClick={() => handleSort('totalQuantity')}
                >
                  <div className="flex items-center justify-center gap-1">
                    Qty
                    {getSortIcon('totalQuantity')}
                  </div>
                </th>
                <th 
                  className="min-w-80 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider cursor-pointer hover:bg-accent transition-colors transition-theme"
                  onClick={() => handleSort('itemCategory')}
                >
                  <div className="flex items-center gap-1">
                    Item
                    {getSortIcon('itemCategory')}
                  </div>
                </th>
                <th 
                  className="w-16 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider cursor-pointer hover:bg-accent transition-colors transition-theme"
                  onClick={() => handleSort('estimatedBidValue')}
                >
                  <div className="flex items-center gap-1">
                    Value
                    {getSortIcon('estimatedBidValue')}
                  </div>
                </th>
                <th 
                  className="w-16 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider cursor-pointer hover:bg-accent transition-colors transition-theme"
                  onClick={() => handleSort('emdAmount')}
                >
                  <div className="flex items-center gap-1">
                    EMD
                    {getSortIcon('emdAmount')}
                  </div>
                </th>
                <th 
                  className="w-16 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider cursor-pointer hover:bg-accent transition-colors transition-theme"
                  onClick={() => handleSort('verificationStatus')}
                >
                  <div className="flex items-center gap-1">
                    Status
                    {getSortIcon('verificationStatus')}
                  </div>
                </th>
                <th className="w-20 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">Actions</th>
              </tr>
            </thead>
            <tbody>
              {paginatedData.map((bid, index) => {
                const bidKey = `${bid.bidNo}-${index}`;
                const preBidSummary = getPreBidSummary(bid.preBidDetail);
                return (
                  <React.Fragment key={bidKey}>
                    {/* Desktop row */}
                    <tr className={`hidden md:table-row ${(bid as any).bidStatus === 'Expired' ? 'opacity-50 pointer-events-none' : 'cursor-pointer hover:bg-accent'} transition-colors duration-150 ease-out border-b border-border transition-theme`} onClick={bid.bidStatus !== 'Expired' ? () => toggleRow(bidKey) : undefined}>
                      <td className="px-3 py-3 text-center">
                        {expandedRow === bidKey ? (
                          <ChevronUp className="h-4 w-4 text-muted-foreground" />
                        ) : (
                          <ChevronDown className="h-4 w-4 text-muted-foreground" />
                        )}
                      </td>
                      <td className="px-3 py-3">
                        <div className="mb-1 flex items-center justify-between gap-2">
                          <div className="font-mono text-sm font-medium text-foreground">{bid.bidNo}</div>
                          {renderFavoriteButton(bid.bidNo, true)}
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {renderKeywordChips(bid, 'desktop')}
                          {renderBidStatusBadge(bid, 'desktop')}
                          <span className="inline-flex items-center px-2 py-0.5 text-xs rounded-full bg-success/10 text-success font-medium transition-theme">
                            Eligible: {(bid as any).eligibleSellerTypes || 'N/A'}
                          </span>
                          <span className="inline-flex items-center px-2 py-0.5 text-xs rounded-full bg-primary/10 text-primary font-medium">
                            Inspection: {(bid as any).inspectionRequired || 'No'}
                          </span>
                          <span className="inline-flex items-center px-2 py-0.5 text-xs rounded-full bg-accent text-accent-foreground font-medium transition-theme">
                            EMD: {Number(bid.emdAmount) === 0 ? 'Zero' : 'Low'}
                          </span>
                        </div>
                      </td>
                      <td className="px-3 py-3 text-center">
                        <span className={`inline-flex items-center justify-center w-7 h-7 rounded-full text-xs font-bold ${
                          bid.score >= 20 ? 'bg-success/10 text-success' : 
                          bid.score >= 10 ? 'bg-warning/10 text-warning' : 
                          'bg-destructive/10 text-destructive transition-theme'
                        }`}>
                          {bid.score || 0}
                        </span>
                      </td>
                      <td className="px-3 py-3 text-sm text-foreground whitespace-nowrap">{renderDateTime(bid.bidStartDate)}</td>
                      <td className="px-3 py-3 text-sm text-foreground whitespace-nowrap">
                        <div className="inline-flex flex-col items-start gap-2">
                          {renderDateTime(bid.endDate)}
                          {getDaysLeftLabel(bid.endDate) ? (
                            <span
                              className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold shadow-sm ${
                                getDaysLeftLabel(bid.endDate) === 'Expired'
                                  ? 'bg-destructive text-destructive-foreground'
                                  : 'bg-orange-500 text-white'
                              }`}
                            >
                              {getDaysLeftLabel(bid.endDate)}
                            </span>
                          ) : null}
                        </div>
                      </td>
                      <td className="px-3 py-3 text-sm text-foreground whitespace-normal break-words transition-theme">
                        <div>{formatValue(bid.ministryStateName)}</div>
                        <div className="inline-flex items-center px-2 py-0.5 text-sm rounded-full bg-primary/10 text-primary font-medium">
                          City: {formatValue(bid.consigneeCity)}
                        </div>
                      </td>
                      <td className="px-3 py-3 text-sm text-foreground whitespace-normal break-words transition-theme">{formatValue(bid.organisationName)}</td>
                      <td className="px-3 py-3 text-sm text-foreground text-center transition-theme">{formatValue(bid.totalQuantity)}</td>
                      <td className="px-3 py-3 text-sm text-foreground whitespace-normal break-words transition-theme">
                        <div className="flex flex-col gap-1">
                          <span>{formatValue(bid.itemCategory)}</span>
                          {renderPreBidBadge(bid.preBidDetail, preBidSummary)}
                        </div>
                      </td>
                      <td className="px-3 py-3 text-sm font-medium text-foreground transition-theme">{formatValue(bid.estimatedBidValue)}</td>
                      <td className="px-3 py-3 text-sm text-foreground transition-theme">{formatValue(bid.emdAmount)}</td>
                      <td className="px-3 py-3">
                        {renderVerificationBadge(bid.verificationStatus)}
                      </td>
                      <td className="px-3 py-3 text-sm">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleViewContractHistory(bid.bidNo);
                          }}
                          className="text-primary hover:underline text-sm font-medium flex items-center gap-1"
                          disabled={contractInsightLoading[bid.bidNo]}
                        >
                          {contractInsightLoading[bid.bidNo] ? (
                            <span>...</span>
                          ) : (
                            <>
                              <TrendingDown className="h-4 w-4" />
                              <span>Price History</span>
                            </>
                          )}
                        </button>
                      </td>
                    </tr>
                    
                    {/* Mobile card view (rendered below as separate list) */}
                    <tr className="hidden">
                      <td colSpan={11} className="p-4">
                        <div
                          onClick={bid.bidStatus !== 'Expired' ? () => openMobileDetailModal(bid) : undefined}
                          className={`border rounded-lg p-4 mb-3 ${(bid as any).bidStatus === 'Expired' ? 'opacity-50 pointer-events-none' : 'cursor-pointer hover:bg-accent/50'} transition-colors`}
                        >
                          <div className="flex justify-between items-start mb-2">
                            <div>
                              <div className="font-bold text-base">{bid.bidNo}</div>
                              <div className="text-xs text-muted-foreground">
                                {getBidMatchedKeywords(bid).join(', ')}
                              </div>
                            </div>
                            <button
                              onClick={bid.bidStatus !== 'Expired' ? () => openMobileDetailModal(bid) : undefined}
                              className={`p-1 rounded ${bid.bidStatus !== 'Expired' ? 'hover:bg-accent' : ''}`}
                              aria-label="Open bid details"
                            >
                              <ChevronDown className="h-4 w-4 text-muted-foreground" />
                            </button>
                          </div>
                          
                          <div className="text-sm mb-2">
                            <div className="font-medium truncate">{formatValue(bid.itemCategory)}</div>
                            {renderPreBidBadge(bid.preBidDetail, preBidSummary, true)}
                            <div className="text-muted-foreground text-xs">{formatValue(bid.ministryStateName)}</div>
                          </div>
                          
                          <div className="flex flex-wrap gap-2 mb-3">
                            {renderBidStatusBadge(bid, 'mobile')}
                            <span className="text-xs bg-success/10 text-success px-2 py-1 rounded">
                              Eligible: {(bid as any).eligibleSellerTypes || 'N/A'}
                            </span>
                            <span className="inline-flex items-center px-2 py-0.5 text-xs rounded-full bg-primary/10 text-primary font-medium">
                              Inspection: {(bid as any).inspectionRequired || 'No'}
                            </span>
                            <span className="text-xs bg-accent text-accent-foreground px-2 py-1 rounded">
                              EMD: {Number(bid.emdAmount) === 0 ? 'Zero' : 'Low'}
                            </span>
                            <span className="text-xs bg-secondary text-secondary-foreground px-2 py-1 rounded">
                              End: {formatValue(bid.endDate)}
                            </span>
                            <span className="text-xs bg-secondary text-secondary-foreground px-2 py-1 rounded">
                              Score: {bid.score || 0}
                            </span>
                            <span className="text-xs bg-secondary text-secondary-foreground px-2 py-1 rounded">
                              Qty: {formatValue(bid.totalQuantity)}
                            </span>
                          </div>
                          
                          <div className="flex flex-wrap gap-2">
                            <span className="text-xs bg-secondary text-secondary-foreground px-2 py-1 rounded">
                              {formatValue(bid.organisationName)}
                            </span>
                            {renderVerificationBadge(bid.verificationStatus)}
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                openMobileDetailModal(bid);
                              }}
                              className="text-primary hover:underline text-xs font-medium"
                            >
                              View Details
                            </button>
                          </div>
                          
                          {/* Mobile expanded content moved to modal */}
                          {false && expandedRow === bidKey && (
                            <div className="mt-4 pt-4 border-t">
                              <div className="detail-grid">
                                {/* Basic Information */}
                                <div className="detail-section-card">
                                  <h4 className="detail-section-title">Basic Information</h4>
                                  <div className="space-y-3">
                                    <div className="detail-item-row">
                                      <span className="detail-label">Bid Number</span>
                                      <span className="detail-value font-mono">{bid.bidNo}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Scan Keyword</span>
                                      <span className="detail-value">{bid.keyword || 'N/A'}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Matched Keywords</span>
                                      <span className="detail-value">{getBidMatchedKeywords(bid).join(', ') || 'N/A'}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Score</span>
                                      <span className={`detail-value font-bold ${bid.score >= 20 ? 'text-success' : ''}`}>
                                        {bid.score || 0}
                                      </span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Type of Bid</span>
                                      <span className="detail-value">{formatValue(bid.typeOfBid)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Verification Status</span>
                                      <span className={`detail-value font-medium ${
                                        bid.verificationStatus === 'Verified' ? 'text-success' :
                                        bid.verificationStatus === 'Pending Verification' ? 'text-warning' :
                                        'text-muted-foreground'
                                      }`}>
                                        {formatValue(bid.verificationStatus)}
                                      </span>
                                    </div>
                                  </div>
                                </div>

                                {/* Organization Details */}
                                <div className="detail-section-card">
                                  <h4 className="detail-section-title">Organization Details</h4>
                                  <div className="space-y-3">
                                    <div className="detail-item-row">
                                      <span className="detail-label">Ministry / State</span>
                                      <span className="detail-value">{formatValue(bid.ministryStateName)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Department</span>
                                      <span className="detail-value">{formatValue(bid.departmentName)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Organization</span>
                                      <span className="detail-value">{formatValue(bid.organisationName)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Office</span>
                                      <span className="detail-value">{formatValue(bid.officeName)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Consignee City</span>
                                      <span className="detail-value">{formatValue(bid.consigneeCity)}</span>
                                    </div>
                                  </div>
                                </div>

                                {/* Bid Details */}
                                <div className="detail-section-card">
                                  <h4 className="detail-section-title">Bid Details</h4>
                                  <div className="space-y-3">
                                    <div className="detail-item-row">
                                      <span className="detail-label">Start Date</span>
                                      <span className="detail-value">{formatValue(bid.bidStartDate)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">End Date</span>
                                      <span className="detail-value">{formatValue(bid.endDate)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Offer Validity</span>
                                      <span className="detail-value">{formatValue(bid.bidOfferValidity)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Opening Date/Time</span>
                                      <span className="detail-value">{formatValue(bid.bidOpeningDateTime)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Pre Bid Detail</span>
                                      <span className="detail-value">{formatValue(bid.preBidDetail)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Tech Clarification</span>
                                      <span className="detail-value">{formatValue(bid.technicalClarificationTime)}</span>
                                    </div>
                                  </div>
                                </div>

                                {/* Financial Requirements */}
                                <div className="detail-section-card">
                                  <h4 className="detail-section-title">Financial Requirements</h4>
                                  <div className="space-y-3">
                                    <div className="detail-item-row">
                                      <span className="detail-label">Total Quantity</span>
                                      <span className="detail-value">{formatValue(bid.totalQuantity)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Item Category</span>
                                      <span className="detail-value">{formatValue(bid.itemCategory)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Estimated Value</span>
                                      <span className="detail-value font-medium">{formatValue(bid.estimatedBidValue)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">EMD Amount</span>
                                      <span className="detail-value">{formatValue(bid.emdAmount)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">ePBG Percentage</span>
                                      <span className="detail-value">{formatValue(bid.epbgPercentage)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Duration of ePBG</span>
                                      <span className="detail-value">{formatValue(bid.durationOfEpbg)}</span>
                                    </div>
                                  </div>
                                </div>

                                {/* Process Details */}
                                <div className="detail-section-card">
                                  <h4 className="detail-section-title">Process Details</h4>
                                  <div className="space-y-3">
                                    <div className="detail-item-row">
                                      <span className="detail-label">Bid to RA Enabled</span>
                                      <span className={`detail-value font-medium ${(bid.bidToRaEnabled === 'Yes') ? 'text-success' : ''}`}>
                                        {formatValue(bid.bidToRaEnabled)}
                                      </span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">RA Qualification Rule</span>
                                      <span className="detail-value">{formatValue(bid.raQualificationRule)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Inspection Required</span>
                                      <span className="detail-value">{formatValue(bid.inspectionRequired)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Min Annual Turnover</span>
                                      <span className="detail-value">{formatValue(bid.minAnnualTurnover)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Years of Experience</span>
                                      <span className="detail-value">{formatValue(bid.yearsExperience)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">MSE Relaxation</span>
                                      <span className="detail-value">{formatValue(bid.mseRelaxation)}</span>
                                    </div>
                                    <div className="detail-item-row">
                                      <span className="detail-label">Startup Relaxation</span>
                                      <span className="detail-value">{formatValue(bid.startupRelaxation)}</span>
                                    </div>
                                  </div>
                                </div>

                                {/* Documents Section */}
                                <div className="detail-section-card md:col-span-2">
                                  <h4 className="detail-section-title">Documents & Links</h4>
                                  <div className="space-y-3">
                                    <div className="detail-item-row">
                                      <span className="detail-label">Documents Required</span>
                                      <span className="detail-value">{formatValue(bid.documentsRequired)}</span>
                                    </div>
                                    {renderDocumentActions(bid, 'link')}
                                  </div>
                                </div>
                              </div>
                            </div>
                          )}
                          
                          {/* Contract History card moved to modal on mobile */}
                          {false && contractInsightVisible === bid.bidNo && (
                            <div className="mt-4 pt-4 border-t border-border bg-accent/30 rounded-lg p-4 animate-fade-in">
                              <div className="flex justify-between items-center mb-3">
                                <h4 className="font-semibold flex items-center gap-1">
                                  <TrendingDown className="h-4 w-4 text-primary" />
                                  Contract Price History
                                </h4>
                                <button 
                                  onClick={() => setContractInsightVisible(null)}
                                  className="text-muted-foreground hover:text-foreground p-1 rounded-full hover:bg-accent"
                                >
                                  <ChevronUp className="h-4 w-4" />
                                </button>
                              </div>
                              
                              {/* Display search categories */}
                              {contractSearchCategories[bid.bidNo] && contractSearchCategories[bid.bidNo].length > 0 && (
                                <div className="mb-3">
                                  <div className="text-xs font-medium text-muted-foreground mb-1">Search Categories:</div>
                                  <div className="flex flex-wrap gap-1">
                                    {contractSearchCategories[bid.bidNo].map((category, idx) => (
                                      <span 
                                        key={idx}
                                        className="inline-flex items-center px-2 py-1 text-xs rounded-full bg-primary/10 text-primary font-medium"
                                      >
                                        {category}
                                      </span>
                                    ))}
                                  </div>
                                </div>
                              )}
                              
                              {contractInsightLoading[bid.bidNo] ? (
                                <div className="py-4 text-center text-muted-foreground text-sm">
                                  <div className="flex justify-center items-center gap-2 mb-1">
                                    <div className="h-3 w-3 animate-spin rounded-full border-2 border-primary border-t-transparent"></div>
                                    <span>Loading...</span>
                                  </div>
                                </div>
                              ) : contractData[bid.bidNo] && contractData[bid.bidNo].length > 0 ? (
                                <div className="space-y-2">
                                  {contractData[bid.bidNo].map((contract, idx) => (
                                    <div key={idx} className="bg-white p-3 rounded border text-xs">
                                      <div className="font-medium">{contract.contract_no}</div>
                                      <div className="grid grid-cols-2 gap-1 mt-1">
                                        <div><span className="text-muted-foreground">Date:</span> {contract.contract_date}</div>
                                        <div><span className="text-muted-foreground">Price:</span> ₹{contract.unit_price.toLocaleString()}</div>
                                        <div><span className="text-muted-foreground">Item:</span> {contract.item_title}</div>
                                        <div><span className="text-muted-foreground">Brand:</span> {contract.brand}</div>
                                      </div>
                                    </div>
                                  ))}
                                </div>
                              ) : (
                                <div className="py-4 text-center text-muted-foreground text-sm">
                                  No historical contract data available
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      </td>
                    </tr>
                    
                    {/* Expanded Desktop Row Details */}
                    {expandedRow === bidKey && (
                      <tr key={`detail-${bidKey}`} className="hidden md:table-row">
                        <td colSpan={11} className="p-0">
                          <div className="p-6 bg-muted animate-expand-detail">
                            <div className="detail-grid">
                              {/* Basic Information */}
                              <div className="detail-section-card-primary">
                                <h4 className="detail-section-title">Basic Information</h4>
                                <div className="space-y-3">
                                  <div className="detail-item-row">
                                    <span className="detail-label">Bid Number</span>
                                    <span className="detail-value font-mono">{bid.bidNo}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Scan Keyword</span>
                                    <span className="detail-value">{bid.keyword || 'N/A'}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Matched Keywords</span>
                                    <span className="detail-value">{getBidMatchedKeywords(bid).join(', ') || 'N/A'}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Score</span>
                                    <span className={`detail-value font-bold ${bid.score >= 20 ? 'text-success' : ''}`}>
                                      {bid.score}
                                    </span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Type of Bid</span>
                                    <span className="detail-value">{formatValue(bid.typeOfBid)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Verification Status</span>
                                    <span className={`detail-value font-medium ${
                                      bid.verificationStatus === 'Verified' ? 'text-success' :
                                      bid.verificationStatus === 'Pending Verification' ? 'text-warning' :
                                      'text-muted-foreground'
                                    }`}>
                                      {formatValue(bid.verificationStatus)}
                                    </span>
                                  </div>
                                </div>
                              </div>

                              {/* Organization Details */}
                              <div className="detail-section-card-primary">
                                <h4 className="detail-section-title">Organization Details</h4>
                                <div className="space-y-3">
                                  <div className="detail-item-row">
                                    <span className="detail-label">Ministry / State</span>
                                    <span className="detail-value">{formatValue(bid.ministryStateName)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Department</span>
                                    <span className="detail-value">{formatValue(bid.departmentName)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Organization</span>
                                    <span className="detail-value">{formatValue(bid.organisationName)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Office</span>
                                    <span className="detail-value">{formatValue(bid.officeName)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Consignee City</span>
                                    <span className="detail-value">{formatValue(bid.consigneeCity)}</span>
                                  </div>
                                </div>
                              </div>

                              {/* Bid Details */}
                              <div className="detail-section-card-primary">
                                <h4 className="detail-section-title">Bid Details</h4>
                                <div className="space-y-3">
                                  <div className="detail-item-row">
                                    <span className="detail-label">Start Date</span>
                                    <span className="detail-value">{formatValue(bid.bidStartDate)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">End Date</span>
                                    <span className="detail-value">{formatValue(bid.endDate)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Offer Validity</span>
                                    <span className="detail-value">{formatValue(bid.bidOfferValidity)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Opening Date/Time</span>
                                    <span className="detail-value">{formatValue(bid.bidOpeningDateTime)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Pre Bid Detail</span>
                                    <span className="detail-value">{formatValue(bid.preBidDetail)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Tech Clarification</span>
                                    <span className="detail-value">{formatValue(bid.technicalClarificationTime)}</span>
                                  </div>
                                </div>
                              </div>

                              {/* Financial Requirements */}
                              <div className="detail-section-card-secondary">
                                <h4 className="detail-section-title">Financial Requirements</h4>
                                <div className="space-y-3">
                                  <div className="detail-item-row">
                                    <span className="detail-label">Total Quantity</span>
                                    <span className="detail-value">{formatValue(bid.totalQuantity)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Item Category</span>
                                    <span className="detail-value">{formatValue(bid.itemCategory)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Estimated Value</span>
                                    <span className="detail-value font-medium">{formatValue(bid.estimatedBidValue)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">EMD Amount</span>
                                    <span className="detail-value">{formatValue(bid.emdAmount)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">ePBG Percentage</span>
                                    <span className="detail-value">{formatValue(bid.epbgPercentage)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Duration of ePBG</span>
                                    <span className="detail-value">{formatValue(bid.durationOfEpbg)}</span>
                                  </div>
                                </div>
                              </div>

                              {/* Process Details */}
                              <div className="detail-section-card-secondary">
                                <h4 className="detail-section-title">Process Details</h4>
                                <div className="space-y-3">
                                  <div className="detail-item-row">
                                    <span className="detail-label">Bid to RA Enabled</span>
                                    <span className={`detail-value font-medium ${(bid.bidToRaEnabled === 'Yes') ? 'text-success' : ''}`}>
                                      {formatValue(bid.bidToRaEnabled)}
                                    </span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">RA Qualification Rule</span>
                                    <span className="detail-value">{formatValue(bid.raQualificationRule)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Inspection Required</span>
                                    <span className="detail-value">{formatValue(bid.inspectionRequired)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Min Annual Turnover</span>
                                    <span className="detail-value">{formatValue(bid.minAnnualTurnover)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Years of Experience</span>
                                    <span className="detail-value">{formatValue(bid.yearsExperience)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">MSE Relaxation</span>
                                    <span className="detail-value">{formatValue(bid.mseRelaxation)}</span>
                                  </div>
                                  <div className="detail-item-row">
                                    <span className="detail-label">Startup Relaxation</span>
                                    <span className="detail-value">{formatValue(bid.startupRelaxation)}</span>
                                  </div>
                                </div>
                              </div>

                              {/* Documents Section */}
                              <div className="detail-section-card-secondary md:col-span-2">
                                <h4 className="detail-section-title">Documents & Links</h4>
                                <div className="space-y-4">
                                  <div className="detail-item-row">
                                    <span className="detail-label">Documents Required</span>
                                    <span className="detail-value">{formatValue(bid.documentsRequired)}</span>
                                  </div>
                                  {renderDocumentActions(bid, 'button')}
                                </div>
                              </div>
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                    
                    {/* Contract History Row - shown only when Price History button is clicked for this bid */}
                    {contractInsightVisible === bid.bidNo && (
                      <tr key={`contract-${bidKey}`} className="hidden md:table-row">
                        <td colSpan={11} className="p-0">
                          <div className="p-6 bg-accent/30 border-t border-border animate-fade-in">
                            <div className="flex justify-between items-center mb-4">
                              <h4 className="text-lg font-semibold flex items-center gap-2">
                                <TrendingDown className="h-5 w-5 text-primary" />
                                Contract Price History
                              </h4>
                              <button 
                                onClick={() => setContractInsightVisible(null)}
                                className="text-muted-foreground hover:text-foreground p-1 rounded-full hover:bg-accent"
                              >
                                <ChevronUp className="h-5 w-5" />
                              </button>
                            </div>
                            
                            {/* Display search categories */}
                            {contractSearchCategories[bid.bidNo] && contractSearchCategories[bid.bidNo].length > 0 && (
                              <div className="mb-4">
                                <div className="text-sm font-medium text-muted-foreground mb-2">Search Categories:</div>
                                <div className="flex flex-wrap gap-2">
                                  {contractSearchCategories[bid.bidNo].map((category, idx) => (
                                    <span 
                                      key={idx}
                                      className="inline-flex items-center px-3 py-1 text-sm rounded-full bg-primary/10 text-primary font-medium"
                                    >
                                      {category}
                                    </span>
                                  ))}
                                </div>
                              </div>
                            )}
                            
                            {contractInsightLoading[bid.bidNo] ? (
                              <div className="py-8 text-center">
                                <div className="flex justify-center items-center gap-2 mb-2">
                                  <div className="h-4 w-4 animate-spin rounded-full border-2 border-primary border-t-transparent"></div>
                                  <BodyText>Loading historical contract prices...</BodyText>
                                </div>
                              </div>
                            ) : contractData[bid.bidNo] && contractData[bid.bidNo].length > 0 ? (
                              <div className="overflow-x-auto">
                                <table className="w-full border rounded-lg">
                                  <thead className="bg-muted">
                                    <tr>
                                      <th className="text-left py-3 px-4 border-r">Contract No</th>
                                      <th className="text-left py-3 px-4 border-r">Date</th>
                                      <th className="text-left py-3 px-4 border-r">Item</th>
                                      <th className="text-left py-3 px-4 border-r">Brand</th>
                                      <th className="text-left py-3 px-4 border-r">Model</th>
                                      <th className="text-left py-3 px-4 border-r">Quantity</th>
                                      <th className="text-left py-3 px-4">Unit Price</th>
                                    </tr>
                                  </thead>
                                  <tbody>
                                    {contractData[bid.bidNo].map((contract, idx) => (
                                      <tr key={idx} className="border-b hover:bg-muted/50">
                                        <td className="py-3 px-4 border-r">{contract.contract_no}</td>
                                        <td className="py-3 px-4 border-r">{contract.contract_date}</td>
                                        <td className="py-3 px-4 border-r">{contract.item_title}</td>
                                        <td className="py-3 px-4 border-r">{contract.brand}</td>
                                        <td className="py-3 px-4 border-r">{contract.model}</td>
                                        <td className="py-3 px-4 border-r">{contract.quantity}</td>
                                        <td className="py-3 px-4">₹{contract.unit_price.toLocaleString()}</td>
                                      </tr>
                                    ))}
                                  </tbody>
                                </table>
                              </div>
                            ) : (
                              <div className="py-8 text-center">
                                <MutedText>No historical contract data available</MutedText>
                              </div>
                            )}
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Mobile Cards */}
        <div className="md:hidden p-3 space-y-3">
          {paginatedData.map((bid, index) => {
            const preBidSummary = getPreBidSummary(bid.preBidDetail);
            return (
            <div
              key={`mobile-${bid.bidNo}-${index}`}
              onClick={bid.bidStatus !== 'Expired' ? () => openMobileDetailModal(bid) : undefined}
              className={`border rounded-lg p-4 ${(bid as any).bidStatus === 'Expired' ? 'opacity-50 pointer-events-none' : 'cursor-pointer hover:bg-accent/50'} transition-colors`}
            >
              <div className="flex justify-between items-start mb-2 gap-2">
                <div className="min-w-0">
                  <div className="font-bold text-base break-all">{bid.bidNo}</div>
                      <div className="mt-1 flex flex-wrap gap-1">
                    {renderKeywordChips(bid, 'mobile')}
                  </div>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0 mt-1">
                  {renderFavoriteButton(bid.bidNo, true)}
                  <ChevronDown className="h-4 w-4 text-muted-foreground" />
                </div>
              </div>

              <div className="text-sm mb-2">
                <div className="font-medium whitespace-normal break-words">{formatValue(bid.itemCategory)}</div>
                {renderPreBidBadge(bid.preBidDetail, preBidSummary, true)}
                <div className="text-muted-foreground text-xs whitespace-normal break-words">{formatValue(bid.ministryStateName)}</div>
              </div>

              <div className="flex flex-wrap gap-2 mb-3">
                {renderBidStatusBadge(bid, 'mobile')}
                <span className="text-xs bg-success/10 text-success px-2 py-1 rounded">Eligible: {(bid as any).eligibleSellerTypes || 'N/A'}</span>
                <span className="inline-flex items-center px-2 py-0.5 text-xs rounded-full bg-primary/10 text-primary font-medium">Inspection: {(bid as any).inspectionRequired || 'No'}</span>
                <span className="text-xs bg-accent text-accent-foreground px-2 py-1 rounded">EMD: {Number(bid.emdAmount) === 0 ? 'Zero' : 'Low'}</span>
                <span className="text-xs bg-secondary text-secondary-foreground px-2 py-1 rounded">End: {formatValue(bid.endDate)}</span>
                <span className="text-xs bg-secondary text-secondary-foreground px-2 py-1 rounded">Score: {bid.score || 0}</span>
                <span className="text-xs bg-secondary text-secondary-foreground px-2 py-1 rounded">Qty: {formatValue(bid.totalQuantity)}</span>
              </div>

              <div className="flex flex-wrap gap-2">
                <span className="text-xs bg-secondary text-secondary-foreground px-2 py-1 rounded whitespace-normal break-words">
                  {formatValue(bid.organisationName)}
                </span>
                {renderVerificationBadge(bid.verificationStatus)}
              </div>
            </div>
          );
          })}
        </div>

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex flex-col md:flex-row items-center justify-between px-3 sm:px-4 md:px-6 py-4 border-t gap-3">
              <MutedText className="text-center md:text-left">
                Showing {(currentPage - 1) * ITEMS_PER_PAGE + 1} to{' '}
                {Math.min(currentPage * ITEMS_PER_PAGE, filteredData.length)} of{' '}
                {totalRecords.toLocaleString()} results
              </MutedText>
            <div className="flex items-center gap-2 w-full md:w-auto justify-center md:justify-end">
              <button
                onClick={() => handlePageChange(currentPage - 1)}
                disabled={currentPage === 1}
                className="p-2 rounded-lg border hover:bg-accent disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <div className="flex items-center gap-1 overflow-x-auto max-w-full pb-1">
                {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
                  let pageNum: number;
                  if (totalPages <= 5) {
                    pageNum = i + 1;
                  } else if (currentPage <= 3) {
                    pageNum = i + 1;
                  } else if (currentPage >= totalPages - 2) {
                    pageNum = totalPages - 4 + i;
                  } else {
                    pageNum = currentPage - 2 + i;
                  }
                  return (
                    <button
                      key={pageNum}
                      onClick={() => handlePageChange(pageNum)}
                      className={`w-8 h-8 rounded-lg text-sm font-medium transition-colors ${
                        currentPage === pageNum
                          ? 'bg-primary text-primary-foreground'
                          : 'hover:bg-accent'
                      }`}
                    >
                      {pageNum}
                    </button>
                  );
                })}
              </div>
              <button
                onClick={() => handlePageChange(currentPage + 1)}
                disabled={currentPage === totalPages}
                className="p-2 rounded-lg border hover:bg-accent disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}
      </div>

      {mobileDetailBid && (
        <div className="fixed inset-0 z-[100] md:hidden">
          <div className="absolute inset-0 bg-black/60" onClick={closeMobileDetailModal} />
          <div className="absolute inset-x-0 bottom-0 max-h-[92vh] rounded-t-2xl bg-card border-t border-border shadow-2xl flex flex-col">
            <div className="flex items-center justify-between p-4 border-b border-border">
              <div className="min-w-0">
                <div className="font-mono text-sm font-semibold truncate">{mobileDetailBid.bidNo}</div>
                <div className="text-xs text-muted-foreground truncate">{getBidMatchedKeywords(mobileDetailBid).join(', ')}</div>
              </div>
              <button
                onClick={closeMobileDetailModal}
                className="h-8 w-8 inline-flex items-center justify-center rounded-md hover:bg-accent"
                aria-label="Close details"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="overflow-y-auto p-4 space-y-4">
              <div className="detail-grid">
                <div className="detail-section-card-primary">
                  <h4 className="detail-section-title">Basic Information</h4>
                  <div className="space-y-3">
                    <div className="detail-item-row"><span className="detail-label">Bid Number</span><span className="detail-value font-mono">{mobileDetailBid.bidNo}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Scan Keyword</span><span className="detail-value">{mobileDetailBid.keyword || 'N/A'}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Matched Keywords</span><span className="detail-value">{getBidMatchedKeywords(mobileDetailBid).join(', ') || 'N/A'}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Score</span><span className={`detail-value font-bold ${mobileDetailBid.score >= 20 ? 'text-success' : ''}`}>{mobileDetailBid.score}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Type of Bid</span><span className="detail-value">{formatValue(mobileDetailBid.typeOfBid)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Verification Status</span><span className={`detail-value font-medium ${mobileDetailBid.verificationStatus === 'Verified' ? 'text-success' : mobileDetailBid.verificationStatus === 'Pending Verification' ? 'text-warning' : 'text-muted-foreground'}`}>{formatValue(mobileDetailBid.verificationStatus)}</span></div>
                  </div>
                </div>

                <div className="detail-section-card-primary">
                  <h4 className="detail-section-title">Organization Details</h4>
                  <div className="space-y-3">
                    <div className="detail-item-row"><span className="detail-label">Ministry / State</span><span className="detail-value">{formatValue(mobileDetailBid.ministryStateName)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Department</span><span className="detail-value">{formatValue(mobileDetailBid.departmentName)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Organization</span><span className="detail-value">{formatValue(mobileDetailBid.organisationName)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Office</span><span className="detail-value">{formatValue(mobileDetailBid.officeName)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Consignee City</span><span className="detail-value">{formatValue(mobileDetailBid.consigneeCity)}</span></div>
                  </div>
                </div>

                <div className="detail-section-card-primary">
                  <h4 className="detail-section-title">Bid Details</h4>
                  <div className="space-y-3">
                    <div className="detail-item-row"><span className="detail-label">Start Date</span><span className="detail-value">{formatValue(mobileDetailBid.bidStartDate)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">End Date</span><span className="detail-value">{formatValue(mobileDetailBid.endDate)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Offer Validity</span><span className="detail-value">{formatValue(mobileDetailBid.bidOfferValidity)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Opening Date/Time</span><span className="detail-value">{formatValue(mobileDetailBid.bidOpeningDateTime)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Pre Bid Detail</span><span className="detail-value">{formatValue(mobileDetailBid.preBidDetail)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Tech Clarification</span><span className="detail-value">{formatValue(mobileDetailBid.technicalClarificationTime)}</span></div>
                  </div>
                </div>

                <div className="detail-section-card-secondary">
                  <h4 className="detail-section-title">Financial Requirements</h4>
                  <div className="space-y-3">
                    <div className="detail-item-row"><span className="detail-label">Total Quantity</span><span className="detail-value">{formatValue(mobileDetailBid.totalQuantity)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Item Category</span><span className="detail-value">{formatValue(mobileDetailBid.itemCategory)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Estimated Value</span><span className="detail-value font-medium">{formatValue(mobileDetailBid.estimatedBidValue)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">EMD Amount</span><span className="detail-value">{formatValue(mobileDetailBid.emdAmount)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">ePBG Percentage</span><span className="detail-value">{formatValue(mobileDetailBid.epbgPercentage)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Duration of ePBG</span><span className="detail-value">{formatValue(mobileDetailBid.durationOfEpbg)}</span></div>
                  </div>
                </div>

                <div className="detail-section-card-secondary">
                  <h4 className="detail-section-title">Process Details</h4>
                  <div className="space-y-3">
                    <div className="detail-item-row"><span className="detail-label">Bid to RA Enabled</span><span className={`detail-value font-medium ${mobileDetailBid.bidToRaEnabled === 'Yes' ? 'text-success' : ''}`}>{formatValue(mobileDetailBid.bidToRaEnabled)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">RA Qualification Rule</span><span className="detail-value">{formatValue(mobileDetailBid.raQualificationRule)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Inspection Required</span><span className="detail-value">{formatValue(mobileDetailBid.inspectionRequired)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Min Annual Turnover</span><span className="detail-value">{formatValue(mobileDetailBid.minAnnualTurnover)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Years of Experience</span><span className="detail-value">{formatValue(mobileDetailBid.yearsExperience)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">MSE Relaxation</span><span className="detail-value">{formatValue(mobileDetailBid.mseRelaxation)}</span></div>
                    <div className="detail-item-row"><span className="detail-label">Startup Relaxation</span><span className="detail-value">{formatValue(mobileDetailBid.startupRelaxation)}</span></div>
                  </div>
                </div>

                <div className="detail-section-card-secondary md:col-span-2">
                  <h4 className="detail-section-title">Documents & Links</h4>
                  <div className="space-y-4">
                    <div className="detail-item-row"><span className="detail-label">Documents Required</span><span className="detail-value">{formatValue(mobileDetailBid.documentsRequired)}</span></div>
                    {renderDocumentActions(mobileDetailBid, 'button')}
                  </div>
                </div>
              </div>

              <div className="detail-section-card-secondary">
                <div className="flex justify-between items-center mb-4">
                  <h4 className="text-lg font-semibold flex items-center gap-2">
                    <TrendingDown className="h-5 w-5 text-primary" />
                    Contract Price History
                  </h4>
                  <button
                    onClick={() => handleViewContractHistory(mobileDetailBid.bidNo)}
                    className="inline-flex items-center gap-2 px-3 py-2 bg-primary text-primary-foreground rounded-lg text-sm font-medium"
                    disabled={contractInsightLoading[mobileDetailBid.bidNo]}
                  >
                    {contractInsightLoading[mobileDetailBid.bidNo] ? 'Loading...' : 'Price History'}
                  </button>
                </div>

                {contractSearchCategories[mobileDetailBid.bidNo] && contractSearchCategories[mobileDetailBid.bidNo].length > 0 && (
                  <div className="mb-4">
                    <div className="text-sm font-medium text-muted-foreground mb-2">Search Categories:</div>
                    <div className="flex flex-wrap gap-2">
                      {contractSearchCategories[mobileDetailBid.bidNo].map((category, idx) => (
                        <span key={idx} className="inline-flex items-center px-3 py-1 text-sm rounded-full bg-primary/10 text-primary font-medium">
                          {category}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {contractInsightVisible === mobileDetailBid.bidNo && (
                  <>
                    {contractInsightLoading[mobileDetailBid.bidNo] ? (
                      <div className="py-6 text-center">
                        <div className="flex justify-center items-center gap-2 mb-2">
                          <div className="h-4 w-4 animate-spin rounded-full border-2 border-primary border-t-transparent"></div>
                          <BodyText>Loading historical contract prices...</BodyText>
                        </div>
                      </div>
                    ) : contractData[mobileDetailBid.bidNo] && contractData[mobileDetailBid.bidNo].length > 0 ? (
                      <div className="space-y-2">
                        {contractData[mobileDetailBid.bidNo].map((contract, idx) => (
                          <div key={idx} className="bg-background border border-border rounded-lg p-3 text-sm">
                            <div className="font-medium">{contract.contract_no}</div>
                            <div className="grid grid-cols-2 gap-2 mt-2 text-xs">
                              <div><span className="text-muted-foreground">Date:</span> {contract.contract_date}</div>
                              <div><span className="text-muted-foreground">Price:</span> Rs {contract.unit_price.toLocaleString()}</div>
                              <div><span className="text-muted-foreground">Item:</span> {contract.item_title}</div>
                              <div><span className="text-muted-foreground">Brand:</span> {contract.brand}</div>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="py-6 text-center">
                        <MutedText>No historical contract data available</MutedText>
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {aiAnalysisVisible && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm" onClick={closeAiAnalysis}>
          <div
            className="mx-auto mt-6 w-[96vw] max-w-5xl rounded-2xl border border-border bg-background shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between border-b border-border px-5 py-4 bg-gradient-to-r from-primary/10 via-primary/5 to-transparent">
              <div className="min-w-0">
                <div className="inline-flex items-center gap-2 rounded-full bg-primary/15 px-3 py-1 text-sm font-semibold text-primary">
                  <Bot className="h-4 w-4" />
                  AI Tender Analysis
                </div>
                <div className="mt-2 truncate font-mono text-base md:text-lg font-bold text-foreground">
                  {aiAnalysisBidNo}
                </div>
                <p className="text-xs md:text-sm text-muted-foreground">
                  Structured summary from bid and linked documents
                </p>
              </div>
              <button
                onClick={closeAiAnalysis}
                className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-border bg-background hover:bg-accent transition-colors"
                aria-label="Close AI analysis"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="max-h-[78vh] overflow-auto px-5 py-4">
              {aiAnalysisLoading && (
                <div className="flex items-center gap-2 rounded-lg border border-primary/20 bg-primary/5 p-4 text-sm text-muted-foreground">
                  <div className="h-4 w-4 animate-spin rounded-full border-2 border-primary border-t-transparent"></div>
                  Generating AI analysis for this bid...
                </div>
              )}
              {!aiAnalysisLoading && aiAnalysisError && (
                <div className="rounded-md border border-destructive/40 bg-destructive/5 p-3 text-sm text-destructive">
                  {aiAnalysisError}
                </div>
              )}
              {!aiAnalysisLoading && !aiAnalysisError && (
                <div className="space-y-4">
                  {aiAnalysisSections.length > 0 ? (
                    aiAnalysisSections.map((section, idx) => (
                      <div
                        key={`${section.title}-${idx}`}
                        className="rounded-xl border border-border bg-card p-4"
                      >
                        <h4 className="mb-2 text-sm md:text-base font-semibold text-foreground">{section.title}</h4>
                        <pre
                          className={`whitespace-pre-wrap text-sm leading-relaxed text-foreground ${
                            section.title.toUpperCase() === 'DOCUMENT' ? 'max-h-64 overflow-auto pr-1' : ''
                          }`}
                        >
                          {section.content}
                        </pre>
                      </div>
                    ))
                  ) : (
                    <div className="rounded-xl border border-border bg-card p-4">
                      <pre className="whitespace-pre-wrap text-sm leading-relaxed text-foreground">{aiAnalysisText}</pre>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
      
      {/* Document Viewer Component */}
      <DocumentViewer
        url={currentDocumentUrl}
        fileName={currentDocumentName}
        isVisible={documentViewerVisible}
        onClose={closeDocumentViewer}
        onDownload={handleOpenInBrowser}
      />
    </div>
  );
}
