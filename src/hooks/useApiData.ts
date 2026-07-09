import { useState, useEffect } from 'react';
import type { AllBid, MasterBid, BidStats } from '@/types/bid';
import { getFullApiUrl } from '@/lib/api-config';

interface ApiData {
  allBids: MasterBid[];
  relevantBids: MasterBid[];
  masterData: MasterBid[];
  masterDataCount: number;
  stats: BidStats;
  loading: boolean;
  error: string | null;
}

function parseMatchedKeywords(rawWhyRelevant: unknown, fallbackKeyword: unknown): string[] {
  const fromWhyRelevant = String(rawWhyRelevant || '')
    .split(',')
    .map((k) => k.trim())
    .filter((k) => k.length > 0);

  if (fromWhyRelevant.length > 0) {
    return Array.from(new Set(fromWhyRelevant));
  }

  const fallback = String(fallbackKeyword || '').trim();
  return fallback ? [fallback] : [];
}

export function useApiData(userId: number | null, refreshKey: number = 0): ApiData {
  const [allBids, setAllBids] = useState<MasterBid[]>([]);
  const [relevantBids, setRelevantBids] = useState<MasterBid[]>([]);
  const [masterData, setMasterData] = useState<MasterBid[]>([]);
  const [masterDataCount, setMasterDataCount] = useState(0);
  const [stats, setStats] = useState<BidStats>({
    relevantBids: 0,
    newBidsToday: 0,
    extendedBids: 0,
    closingSoon: 0,
    boqBids: 0,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isCancelled = false;

    const loadApiData = async () => {
      if (!userId) {
        setLoading(false);
        setError('User ID required');
        return;
      }

      setLoading(true);
      setError(null);

      // Load dashboard stats first
      try {
        const token = localStorage.getItem('token');
        const statsResponse = await fetch(getFullApiUrl('dashboard'), {
          headers: { 'Authorization': `Bearer ${token}` }
        });
        
        if (statsResponse.ok) {
          const statsData = await statsResponse.json();
          if (!isCancelled) {
            setStats({
              relevantBids: statsData.relevantBids || 0,
              newBidsToday: statsData.newBidsToday || 0,
              extendedBids: statsData.extendedBids || 0,
              closingSoon: statsData.closingSoon || 0,
              boqBids: statsData.boqBids || 0,
            });
          }
        }
      } catch (err) {
        console.error('Failed to load dashboard stats:', err);
      }

      try {
        // Load RELEVANT BIDS FIRST (higher priority) - only first page for immediate display
        const token = localStorage.getItem('token');
        const headers = {
          'Authorization': `Bearer ${token}`
        };
        
        const relevantBidsResponse = await fetch(getFullApiUrl(`data/relevant-bids?page=1&limit=100`), {
          headers
        });
        
        if (!relevantBidsResponse.ok) throw new Error(`HTTP error! status: ${relevantBidsResponse.status}`);
        
        const relevantBidsPageData = await relevantBidsResponse.json();
        
        if (!relevantBidsPageData.success) {
          throw new Error(relevantBidsPageData.error || 'Failed to fetch relevant bids');
        }

        // Transform relevant bids data
        const relevantBidsData: MasterBid[] = relevantBidsPageData.data.map((item: any) => ({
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
        }));

        // SET RELEVANT BIDS IMMEDIATELY - user sees data fast!
        setRelevantBids(relevantBidsData);
        setMasterData(relevantBidsData); // Use relevant bids as master data initially
        setMasterDataCount(relevantBidsData.length);
        
        // STOP LOADING STATE - user can see data now!
        if (!isCancelled) {
          setLoading(false);
        }
        
        // Load ALL BIDS in background (lower priority - only used in specific section)
        loadAllBidsInBackground(token, isCancelled);
        
        // Load ALL RELEVANT BIDS in background for master data
        loadRelevantBidsInBackground(token, isCancelled);
        
        // Stats are now fetched separately via /api/dashboard endpoint
      } catch (err) {
        console.error('Error loading API data:', err);
        if (!isCancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load data');
          setAllBids([]);
          setRelevantBids([]);
          setMasterData([]);
          setLoading(false);
        }
      }
    };

    // Background loader for all bids
    const loadAllBidsInBackground = async (token: string | null, isCancelled: boolean) => {
      try {
        let allBidsData: MasterBid[] = [];
        let allBidsPage = 1;
        let allBidsHasMore = true;
        
        while (allBidsHasMore && !isCancelled) {
          const headers = {
            'Authorization': `Bearer ${token}`
          };
          
          const allBidsResponse = await fetch(getFullApiUrl(`data/all-bids?page=${allBidsPage}&limit=100`), {
            headers
          });
          
          if (!allBidsResponse.ok) break; // Stop on error
          
          const allBidsPageData = await allBidsResponse.json();
          
          if (!allBidsPageData.success) break;

          // Transform current page data
          const currentPageBids: MasterBid[] = allBidsPageData.data.map((item: any) => ({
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
          }));

          // Add current page to the full dataset
          allBidsData = [...allBidsData, ...currentPageBids];
          
          // Check if there are more pages to fetch
          const totalFetched = allBidsData.length;
          const totalCount = allBidsPageData.count || 0;
          allBidsHasMore = totalFetched < totalCount;
          allBidsPage++;
          
        }

        if (!isCancelled) {
          setAllBids(allBidsData);
        }
      } catch (err) {
        console.error('Background all bids loading failed:', err);
        // Don't set error state for background loading
      }
    };

    // Background loader for all relevant bids
    const loadRelevantBidsInBackground = async (token: string | null, isCancelled: boolean) => {
      try {
        let relevantBidsData: MasterBid[] = [];
        let relevantBidsPage = 1;
        let relevantBidsHasMore = true;
        
        while (relevantBidsHasMore && !isCancelled) {
          const headers = {
            'Authorization': `Bearer ${token}`
          };
          
          const relevantBidsResponse = await fetch(getFullApiUrl(`data/relevant-bids?page=${relevantBidsPage}&limit=100`), {
            headers
          });
          
          if (!relevantBidsResponse.ok) break; // Stop on error
          
          const relevantBidsPageData = await relevantBidsResponse.json();
          
          if (!relevantBidsPageData.success) break;

          // Transform current page data
          const currentPageBids: MasterBid[] = relevantBidsPageData.data.map((item: any) => ({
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
          }));

          // Add current page to the full dataset
          relevantBidsData = [...relevantBidsData, ...currentPageBids];
          if (!isCancelled) {
            setMasterDataCount(relevantBidsData.length);
          }
          
          // Check if there are more pages to fetch
          const totalFetched = relevantBidsData.length;
          const totalCount = relevantBidsPageData.count || 0;
          relevantBidsHasMore = totalFetched < totalCount;
          relevantBidsPage++;
          
        }

        if (!isCancelled) {
          setRelevantBids(relevantBidsData);
          setMasterData(relevantBidsData); // Update master data with all relevant bids
          setMasterDataCount(relevantBidsData.length);
        }
      } catch (err) {
        console.error('Background relevant bids loading failed:', err);
        // Don't set error state for background loading
      }
    };

    loadApiData();

    return () => {
      isCancelled = true;
    };
  }, [userId, refreshKey]);

  return { allBids, relevantBids, masterData, masterDataCount, stats, loading, error };
}
