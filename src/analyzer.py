# src/analyzer.py - Enhanced version with comprehensive party extraction
import re
import logging
from typing import List, Dict, Tuple, Optional, Set
from src.models import (
    ContractAnalysis, BriefAnalysis, CaseLawAnalysis,
    RegulationAnalysis, EntityExtraction
)
from src.config import settings

logger = logging.getLogger(__name__)

class LegalDocumentAnalyzer:
    """Advanced legal document analyzer with comprehensive party extraction."""
    
    def __init__(self):
        # Enhanced party extraction patterns for all document types
        self.party_patterns = {
            'contract': [
                # Traditional contract patterns
                r'(?:party|parties)(?:\s+of\s+the\s+first\s+part|,?\s+hereinafter\s+referred\s+to\s+as)\s*["\']?([^"\'\n,]{3,50})["\']?',
                r'between\s+([^,\n]{3,50})(?:\s*,\s*(?:a\s+)?(?:corporation|company|llc|inc|ltd))?',
                r'(?:contractor|client|vendor|supplier|customer|lessor|lessee|employer|employee):\s*([^\n]{3,50})',
                r'([A-Z][a-zA-Z\s&]+(?:Corporation|Company|LLC|Inc|Ltd|Co)\.?)',
                # Enhanced patterns
                r'this\s+(?:agreement|contract)\s+is\s+between\s+([^,\n]+)\s+and\s+([^,\n]+)',
                r'(?:first\s+party|second\s+party)(?:,\s+)?([^,\n]{3,50})',
                r'(?:licensor|licensee|grantor|grantee|buyer|seller|tenant|landlord)(?:,\s+)?([^,\n]{3,50})',
                r'(?:represented\s+by|acting\s+through)\s+([^,\n]{3,50})',
            ],
            'brief': [
                # Legal brief patterns
                r'(?:plaintiff|petitioner)(?:,\s+)?([^,\n]{3,100})',
                r'(?:defendant|respondent)(?:,\s+)?([^,\n]{3,100})',
                r'(?:appellant|appellee)(?:,\s+)?([^,\n]{3,100})',
                r'(?:movant|non-movant)(?:,\s+)?([^,\n]{3,100})',
                r'on\s+behalf\s+of\s+([^,\n]{3,100})',
                r'representing\s+([^,\n]{3,100})',
                r'counsel\s+for\s+([^,\n]{3,100})',
                r'(?:cross-)?(?:complainant|claimant)(?:,\s+)?([^,\n]{3,100})',
                # Entity patterns in briefs
                r'([A-Z][a-zA-Z\s&]+(?:Corporation|Company|LLC|Inc|Ltd|Co|Corp)\.?)',
                r'(?:the\s+)?([A-Z][a-zA-Z\s]+(?:Department|Agency|Commission|Board|Authority))',
                r'(?:state\s+of\s+|people\s+of\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            ],
            'case_law': [
                # Case law patterns
                r'([A-Z][a-zA-Z\s&,]+)\s+v\.?\s+([A-Z][a-zA-Z\s&,]+)',
                r'(?:plaintiff|petitioner|appellant)(?:[-\s])?([^,\n]{3,100})',
                r'(?:defendant|respondent|appellee)(?:[-\s])?([^,\n]{3,100})',
                r'(?:In\s+re|Ex\s+parte)\s+([A-Z][a-zA-Z\s&,]+)',
                r'(?:United\s+States|State\s+of\s+[A-Z][a-z]+)\s+v\.?\s+([^,\n]{3,100})',
                r'([A-Z][a-zA-Z\s&]+(?:Corporation|Company|LLC|Inc|Ltd|Co)\.?)\s+v\.?',
                r'v\.?\s+([A-Z][a-zA-Z\s&]+(?:Corporation|Company|LLC|Inc|Ltd|Co)\.?)',
                # Government entities
                r'(?:United\s+States|U\.S\.)\s+(?:v\.?\s+)?([^,\n]{3,100})',
                r'(?:State\s+of\s+|People\s+of\s+|Commonwealth\s+of\s+)([A-Z][a-z]+)',
            ],
            'regulation': [
                # Regulatory document patterns
                r'(?:regulated\s+entity|regulated\s+party|licensee|registrant)(?:,\s+)?([^,\n]{3,100})',
                r'(?:subject\s+to|applicable\s+to|governing)\s+([^,\n]{3,100})',
                r'([A-Z][a-zA-Z\s&]+(?:Corporation|Company|LLC|Inc|Ltd|Co)\.?)',
                r'(?:financial\s+institution|bank|credit\s+union|insurance\s+company)(?:,\s+)?([^,\n]{3,100})',
                r'(?:agency|department|commission|bureau|office)\s+of\s+([^,\n]{3,100})',
                r'(?:covered\s+entity|covered\s+person)(?:,\s+)?([^,\n]{3,100})',
                r'(?:issuer|sponsor|provider|operator)(?:,\s+)?([^,\n]{3,100})',
            ]
        }
        
        # Patterns to exclude (common false positives)
        self.exclusion_patterns = [
            r'page\s+\d+',
            r'section\s+\d+',
            r'exhibit\s+[a-z]',
            r'paragraph\s+\d+',
            r'line\s+\d+',
            r'witness\s+whereof',
            r'executed\s+on',
            r'effective\s+date',
            r'termination\s+date',
            r'governing\s+law',
            r'jurisdiction\s+and',
            r'attorney\s+fees',
            r'legal\s+proceedings',
            r'notices\s+and',
            r'entire\s+agreement',
            r'force\s+and\s+effect',
        ]
        
        # Organization suffixes for better entity recognition
        self.org_suffixes = {
            'Corporation', 'Corp', 'Company', 'Co', 'LLC', 'Inc', 'Ltd', 'LP', 'LLP',
            'Partnership', 'Trust', 'Foundation', 'Association', 'Institute', 'Union',
            'Society', 'Group', 'Holdings', 'Enterprises', 'Industries', 'Services',
            'Systems', 'Technologies', 'Solutions', 'Consulting', 'Management'
        }
        
        # Government entity patterns
        self.government_patterns = [
            r'United\s+States(?:\s+of\s+America)?',
            r'U\.S\.(?:\s+Government)?',
            r'State\s+of\s+([A-Z][a-z]+)',
            r'People\s+of\s+(?:the\s+State\s+of\s+)?([A-Z][a-z]+)',
            r'Commonwealth\s+of\s+([A-Z][a-z]+)',
            r'(?:City|County|Municipality)\s+of\s+([A-Z][a-zA-Z\s]+)',
            r'([A-Z][a-zA-Z\s]+)\s+(?:Department|Agency|Commission|Board|Authority|Bureau|Office)',
        ]

        # Initialize other patterns (keeping existing ones)
        self.contract_patterns = {
            'dates': [
                r'(?:effective|start|commencement|termination|expiration|execution)\s+date:?\s*([^\n,]{5,30})',
                r'(?:dated|executed|signed)(?:\s+on|\s+this)?\s*([^\n,]{5,30})',
                r'(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
                r'([A-Za-z]+\s+\d{1,2},?\s+\d{4})',
            ],
            'obligations': [
                r'(?:shall|will|must|agrees?\s+to|undertakes?\s+to|covenants?\s+to)\s+([^.]{10,200})',
                r'(?:responsible|liable)\s+for\s+([^.]{5,200})',
                r'(?:duties|obligations|responsibilities)(?:\s+include|\s+are|\s*:)\s*([^.]{10,200})',
            ],
            'termination': [
                r'(?:termination|terminate|end|expire)[^.]*?([^.]{20,200}\.)',
                r'(?:upon|in\s+case\s+of|if).*?(?:termination|breach)[^.]*?([^.]{20,200}\.)',
                r'(?:either\s+party\s+may|party\s+may)\s+terminate[^.]*?([^.]{10,200}\.)',
            ],
            'governing_law': [
                r'(?:governed\s+by|subject\s+to).*?(?:laws?\s+of\s+)?([A-Za-z\s]{3,30})(?:\s+law)?',
                r'jurisdiction\s+of\s+([A-Za-z\s]{3,50})',
                r'laws?\s+of\s+(?:the\s+)?([A-Za-z\s]{3,30})\s+shall\s+govern',
            ],
            'payment': [
                r'(?:payment|pay|compensation|fee|amount).*?(\$[\d,]+(?:\.\d{2})?)',
                r'(?:within|due|payable).*?(\d+\s+days)',
                r'(?:monthly|quarterly|annually|yearly)\s+(?:payment|fee)\s+of\s+(\$[\d,]+(?:\.\d{2})?)',
            ],
            'dispute_resolution': [
                r'(?:disputes?|disagreements?).*?(?:resolved|settled)\s+(?:by|through)\s+([^.]{10,100})',
                r'(?:arbitration|mediation|litigation)[^.]*?([^.]{10,100}\.)',
            ]
        }
        
        # Keep other existing patterns...
        self.brief_patterns = {
            'citations': [
                r'(\d+\s+[A-Za-z\.]+\s+\d+(?:\s+\(\d{4}\))?)',
                r'([A-Za-z\s&]+\s+v\.?\s+[A-Za-z\s&]+,?\s+\d+[^,\n]{5,50})',
                r'(\d+\s+U\.S\.C?\.?\s+(?:§\s*)?\d+)',
            ],
            'issues': [
                r'(?:issue|question|matter)(?:\s+presented)?:?\s*([^.]{10,200})',
                r'(?:whether|if)(?:\s+the)?([^.]{10,200})',
                r'(?:court\s+should|this\s+court)([^.]{10,200})',
            ],
            'relief': [
                r'(?:seeks?|requests?|prays?\s+for)(?:\s+the\s+following)?(?:\s+relief)?:?\s*([^.]{10,200})',
                r'(?:wherefore|therefore).*?(?:prays?|requests?)([^.]{10,200})',
                r'(?:plaintiff|petitioner)\s+respectfully\s+requests([^.]{10,200})',
            ],
            'arguments': [
                r'(?:argues?|contends?|maintains?|asserts?)(?:\s+that)?\s+([^.]{15,200})',
                r'(?:it\s+is\s+(?:clear|evident|obvious)\s+that)([^.]{10,200})',
            ]
        }
        
        # Case law and regulation patterns remain the same...
        self.case_patterns = {
            'case_name': [
                r'^([A-Za-z\s&,]+\s+v\.?\s+[A-Za-z\s&,]+)',
                r'(?:In\s+re|Ex\s+parte)\s+([A-Za-z\s&,]+)',
                r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+v\.?\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            ],
            'court': [
                r'((?:United\s+States\s+)?(?:Supreme\s+Court|Court\s+of\s+Appeals?|District\s+Court|Superior\s+Court|Circuit\s+Court)(?:\s+of\s+[A-Za-z\s]+)?)',
                r'((?:State|Federal)\s+(?:Supreme\s+)?Court(?:\s+of\s+[A-Za-z\s]+)?)',
            ],
            'holding': [
                r'(?:held|holding|concluded?|ruled?|decided?)(?:\s+that)?:?\s*([^.]{20,300}\.)',
                r'(?:we\s+hold|this\s+court\s+holds?)\s+(?:that\s+)?([^.]{20,300}\.)',
            ],
            'legal_principles': [
                r'(?:principle|rule|doctrine|standard)(?:\s+of\s+law)?(?:\s+is|\s+states?)\s+(?:that\s+)?([^.]{15,200})',
                r'(?:established|settled)\s+(?:law|principle)(?:\s+is|\s+that)\s+([^.]{15,200})',
            ]
        }
        
        self.regulation_patterns = {
            'regulation_number': [
                r'(?:Section|§)\s*(\d+(?:\.\d+)*)',
                r'(?:Regulation|Rule)\s+([A-Z]?\d+(?:[.-]\d+)*)',
                r'(\d+\s+C\.?F\.?R\.?\s+\d+(?:\.\d+)*)',
            ],
            'requirements': [
                r'(?:shall|must|required?\s+to|obligated\s+to)\s+([^.]{10,200})',
                r'(?:it\s+is\s+)?(?:mandatory|required|necessary)\s+(?:that\s+)?([^.]{10,200})',
            ],
            'penalties': [
                r'(?:penalty|fine|sanction).*?(?:of|up\s+to)\s+(\$[\d,]+(?:\.\d{2})?)',
                r'(?:violation|breach).*?(?:punishable|subject\s+to)([^.]{10,200})',
            ],
            'effective_date': [
                r'(?:effective|takes?\s+effect)(?:\s+on)?\s*([A-Za-z\s\d,]+)',
            ]
        }

    def extract_parties_from_text(self, text: str, doc_type: str) -> List[str]:
        """
        Extract parties from legal document text based on document type.
        
        Args:
            text: The document text
            doc_type: The type of document (contract, brief, case_law, regulation)
            
        Returns:
            List of unique party names found in the document
        """
        parties = set()
        text_lower = text.lower()
        
        # Get relevant patterns for document type
        patterns = self.party_patterns.get(doc_type, [])
        if not patterns:
            # Fallback to all patterns if document type not recognized
            patterns = []
            for pattern_list in self.party_patterns.values():
                patterns.extend(pattern_list)
        
        # Extract parties using patterns
        for pattern in patterns:
            try:
                matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
                for match in matches:
                    # Handle different group structures
                    if match.groups():
                        # If there are groups, extract all non-empty groups
                        for group in match.groups():
                            if group and group.strip():
                                party = self._clean_party_name(group.strip())
                                if party and self._is_valid_party(party):
                                    parties.add(party)
                    else:
                        # If no groups, use the entire match
                        party = self._clean_party_name(match.group().strip())
                        if party and self._is_valid_party(party):
                            parties.add(party)
            except re.error as e:
                logger.warning(f"Invalid regex pattern: {pattern}. Error: {e}")
                continue
        
        # Extract government entities
        for pattern in self.government_patterns:
            try:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                for match in matches:
                    if match.groups():
                        for group in match.groups():
                            if group and group.strip():
                                party = self._clean_party_name(group.strip())
                                if party and self._is_valid_party(party):
                                    parties.add(party)
                    else:
                        party = self._clean_party_name(match.group().strip())
                        if party and self._is_valid_party(party):
                            parties.add(party)
            except re.error as e:
                logger.warning(f"Invalid government pattern: {pattern}. Error: {e}")
                continue
        
        # Special handling for vs. cases (extract both parties)
        vs_patterns = [
            r'([A-Z][a-zA-Z\s&,\.]+)\s+v\.?\s+([A-Z][a-zA-Z\s&,\.]+)',
            r'([A-Z][a-zA-Z\s&,\.]+)\s+vs\.?\s+([A-Z][a-zA-Z\s&,\.]+)',
        ]
        
        for pattern in vs_patterns:
            try:
                matches = re.finditer(pattern, text)
                for match in matches:
                    if len(match.groups()) >= 2:
                        party1 = self._clean_party_name(match.group(1).strip())
                        party2 = self._clean_party_name(match.group(2).strip())
                        
                        if party1 and self._is_valid_party(party1):
                            parties.add(party1)
                        if party2 and self._is_valid_party(party2):
                            parties.add(party2)
            except re.error as e:
                logger.warning(f"Invalid vs pattern: {pattern}. Error: {e}")
                continue
        
        # Convert to sorted list and limit results
        sorted_parties = sorted(list(parties))
        return sorted_parties[:20]  # Limit to top 20 parties

    def _clean_party_name(self, name: str) -> str:
        """Clean and normalize party names."""
        if not name:
            return ""
        
        # Remove common prefixes/suffixes
        name = re.sub(r'^(?:the\s+|a\s+|an\s+)', '', name, flags=re.IGNORECASE)
        name = re.sub(r'(?:,\s*(?:inc|llc|corp|ltd|co|corporation|company)\.?)$', '', name, flags=re.IGNORECASE)
        
        # Remove extra whitespace
        name = re.sub(r'\s+', ' ', name).strip()
        
        # Remove quotes and similar characters
        name = name.strip('"\'()[]{}')
        
        # Capitalize properly
        if name.isupper() or name.islower():
            name = name.title()
        
        return name

    def _is_valid_party(self, party: str) -> bool:
        """Validate if a string is a valid party name."""
        if not party or len(party) < 2:
            return False
        
        # Check against exclusion patterns
        party_lower = party.lower()
        for pattern in self.exclusion_patterns:
            if re.search(pattern, party_lower):
                return False
        
        # Must contain at least one letter
        if not re.search(r'[a-zA-Z]', party):
            return False
        
        # Skip very common legal terms
        common_terms = {
            'court', 'judge', 'jury', 'trial', 'case', 'matter', 'action',
            'proceeding', 'hearing', 'motion', 'order', 'judgment', 'decision',
            'appeal', 'brief', 'document', 'exhibit', 'page', 'section',
            'paragraph', 'line', 'date', 'time', 'place', 'jurisdiction',
            'agreement', 'contract', 'party', 'parties', 'law', 'legal',
            'attorney', 'counsel', 'lawyer', 'firm', 'office', 'department'
        }
        
        if party_lower in common_terms:
            return False
        
        # Skip single words that are likely not party names (unless they're organizations)
        words = party.split()
        if len(words) == 1 and not any(suffix in party for suffix in self.org_suffixes):
            if not re.match(r'^[A-Z][a-z]+$', party):  # Proper noun
                return False
        
        return True

    def classify_document(self, text: str) -> Tuple[str, float]:
        """Classify document type with improved scoring."""
        # Keep existing classification logic but ensure parties are extracted for all types
        text_lower = text.lower()
        text_length = len(text.split())
        
        indicators = {
            'contract': {
                'keywords': ['party', 'parties', 'whereas', 'consideration', 'termination', 'breach', 'agreement',
                           'covenant', 'warranty', 'employer', 'employee', 'contractor', 'client', 'vendor',
                           'supplier', 'lessor', 'lessee', 'effective date', 'execution'],
                'phrases': ['party of the first part', 'hereby agrees', 'in consideration of', 'subject to the terms',
                          'this agreement', 'employment contract', 'service agreement', 'between', 'hereinafter referred to as',
                          'made and entered into', 'effective date', 'in witness whereof'],
                'structural': ['whereas', 'now therefore', 'in witness whereof', 'definitions', 'terms and conditions'],
                'strong_indicators': ['employment contract', 'service contract', 'consulting agreement', 'lease agreement',
                                    'purchase agreement', 'hereinafter referred to as', 'between.*and', 'party.*party'],
                'weight': 0
            },
            'brief': {
                'keywords': ['plaintiff', 'defendant', 'motion', 'memorandum', 'relief', 'prayer', 'respectfully',
                           'submits', 'honorable', 'court', 'your honor'],
                'phrases': ['comes now', 'respectfully submits', 'wherefore plaintiff', 'this honorable court',
                          'motion for', 'prayer for relief', 'comes before'],
                'structural': ['statement of facts', 'argument', 'conclusion', 'relief sought', 'prayer'],
                'strong_indicators': ['motion for', 'respectfully submits', 'honorable court', 'prayer for relief'],
                'weight': 0
            },
            'case_law': {
                'keywords': ['opinion', 'judgment', 'held', 'reversed', 'affirmed', 'remanded', 'appeal', 'justice',
                           'court', 'decided', 'ruling', 'disposition'],
                'phrases': ['this case', 'the court', 'we hold that', 'it is ordered', 'court held',
                          'court finds', 'court rules'],
                'structural': ['facts', 'holding', 'analysis', 'disposition', 'conclusion of law'],
                'strong_indicators': ['court held', 'we hold that', 'court of appeals', 'supreme court', 'opinion of the court', 
                                    'it is so ordered', 'unjust', 'breach of contract', 'the existence of a contract', 'violation of',
                                    'v\.\s+', 'versus', 'case no', 'docket number', 'circuit judge'],
                'weight': 0
            },
            'regulation': {
                'keywords': ['section', 'subsection', 'regulation', 'cfr', 'federal register', 'compliance',
                           'regulatory', 'agency', 'enforcement', 'violation', 'penalty'],
                'phrases': ['shall comply', 'regulatory requirements', 'code of federal', 'pursuant to',
                          'federal regulation', 'regulatory authority', 'compliance with'],
                'structural': ['applicability', 'requirements', 'enforcement', 'penalties', 'standards'],
                'strong_indicators': [
                        r'section\s+\d+',  # Section numbers
                        r'\d+\s+u\.s\.c\.?\s+§?\s*\d+',  # USC citations
                        r'\d+\s+c\.f\.r\.?\s+§?\s*\d+',  # CFR citations
                        r'public law\s+\d+-\d+',  # Public law references
                        r'this act may be cited', # Citation phrases
                ],
                'weight': 0
            }
        }
        
        # Score based on different criteria
        for doc_type, data in indicators.items():
            # Strong indicator scoring
            for indicator in data['strong_indicators']:
                if re.search(indicator, text_lower):
                    data['weight'] += 10.0
            
            # Keyword scoring
            for keyword in data['keywords']:
                count = text_lower.count(keyword)
                data['weight'] += count * 1.0
            
            # Phrase scoring
            for phrase in data['phrases']:
                count = text_lower.count(phrase)
                data['weight'] += count * 3.0
            
            # Structural element scoring
            for element in data['structural']:
                if element in text_lower:
                    data['weight'] += 2.0
        
        # Normalize by text length
        for doc_type, data in indicators.items():
            if text_length > 0:
                data['normalized_weight'] = data['weight'] / (text_length / 1000)
            else:
                data['normalized_weight'] = 0
        
        # Find best match
        best_match = max(indicators.items(), key=lambda x: x[1]['normalized_weight'])
        doc_type, data = best_match
        
        # Calculate confidence
        total_weight = sum(d['normalized_weight'] for d in indicators.values())
        if total_weight > 0:
            confidence = min(data['normalized_weight'] / total_weight, 1.0)
        else:
            confidence = 0.25
        
        # Boost confidence for strong indicators
        if data['weight'] > 10:
            confidence = min(confidence * 1.3, 1.0)
        elif data['normalized_weight'] > 5:
            confidence = min(confidence * 1.2, 1.0)
        
        return doc_type, confidence

    def analyze_contract(self, text: str) -> ContractAnalysis:
        """Enhanced contract analysis with improved party extraction."""
        # Extract parties using the new comprehensive method
        parties = self.extract_parties_from_text(text, 'contract')
        
        key_dates = []
        obligations = []
        termination_clauses = []
        governing_law = None
        dispute_resolution = None
        payment_terms = []
        
        # Extract dates with type classification
        for pattern in self.contract_patterns['dates']:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                date_str = match.group(1) if match.groups() else match.group()
                context_before = text[max(0, match.start()-50):match.start()].lower()
                
                date_type = 'general'
                if any(word in context_before for word in ['effective', 'start', 'commencement']):
                    date_type = 'effective_date'
                elif any(word in context_before for word in ['termination', 'expiration', 'end']):
                    date_type = 'termination_date'
                elif any(word in context_before for word in ['execution', 'signed', 'dated']):
                    date_type = 'execution_date'
                
                key_dates.append({
                    'date': date_str.strip(),
                    'type': date_type,
                    'context': context_before[-30:] + date_str
                })
        
        # Extract other contract elements (keeping existing logic)
        for pattern in self.contract_patterns['obligations']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                clean_obligation = match.strip()
                if len(clean_obligation) > 10:
                    obligations.append(clean_obligation)
        
        for pattern in self.contract_patterns['termination']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                clean_clause = match.strip()
                if len(clean_clause) > 20:
                    termination_clauses.append(clean_clause)
        
        for pattern in self.contract_patterns['governing_law']:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                governing_law = match.group(1).strip()
                break
        
        for pattern in self.contract_patterns['dispute_resolution']:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                dispute_resolution = match.group(1).strip()
                break
        
        for pattern in self.contract_patterns['payment']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                clean_term = match.strip()
                if clean_term:
                    payment_terms.append(clean_term)
        
        return ContractAnalysis(
            parties=parties,  # Now using enhanced party extraction
            key_dates=key_dates[:15],
            obligations=obligations[:25],
            termination_clauses=termination_clauses[:10],
            governing_law=governing_law,
            dispute_resolution=dispute_resolution,
            payment_terms=payment_terms[:15]
        )

    def analyze_brief(self, text: str) -> BriefAnalysis:
        """Enhanced brief analysis with comprehensive party extraction."""
        # Extract parties using the new method
        parties = self.extract_parties_from_text(text, 'brief')
        
        case_citations = []
        legal_issues = []
        arguments = []
        relief_sought = []
        jurisdiction = None
        
        # Keep existing brief analysis logic
        for pattern in self.brief_patterns['citations']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    match = ' '.join(filter(None, match))
                clean_citation = match.strip()
                if len(clean_citation) > 5:
                    case_citations.append(clean_citation)
        
        for pattern in self.brief_patterns['issues']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                clean_issue = match.strip()
                if len(clean_issue) > 10:
                    legal_issues.append(clean_issue)
        
        for pattern in self.brief_patterns['arguments']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                clean_argument = match.strip()
                if len(clean_argument) > 15:
                    arguments.append(clean_argument)
        
        for pattern in self.brief_patterns['relief']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                clean_relief = match.strip()
                if len(clean_relief) > 10:
                    relief_sought.append(clean_relief)
        
        # Determine jurisdiction
        jurisdiction_indicators = [
            'federal court', 'district court', 'circuit court', 'supreme court',
            'state court', 'superior court', 'municipal court'
        ]
        for indicator in jurisdiction_indicators:
            if indicator in text.lower():
                jurisdiction = indicator.title()
                break
        
        return BriefAnalysis(
            parties=parties,  # New field with extracted parties
            case_citations=list(set(case_citations))[:20],
            legal_issues=legal_issues[:15],
            arguments=arguments[:20],
            relief_sought=relief_sought[:10],
            jurisdiction=jurisdiction
        )

    def analyze_case_law(self, text: str) -> CaseLawAnalysis:
        """Enhanced case law analysis with comprehensive party extraction."""
        # Extract parties using the new method
        parties = self.extract_parties_from_text(text, 'case_law')
        
        case_name = None
        court = None
        date_decided = None
        citations = []
        holding = None
        key_facts = []
        legal_principles = []
        
        # Extract case name (usually at the beginning)
        first_lines = '\n'.join(text.split('\n')[:10])
        for pattern in self.case_patterns['case_name']:
            match = re.search(pattern, first_lines, re.IGNORECASE)
            if match:
                if isinstance(match.groups(), tuple) and len(match.groups()) >= 2:
                    case_name = f"{match.group(1)} v. {match.group(2)}"
                else:
                    case_name = match.group(1).strip()
                break
        
        # Extract court
        for pattern in self.case_patterns['court']:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                court = match.group(1).strip()
                break
        
        # Extract holding
        for pattern in self.case_patterns['holding']:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                holding = match.group(1).strip()
                break
        
        # Extract legal principles
        for pattern in self.case_patterns['legal_principles']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                clean_principle = match.strip()
                if len(clean_principle) > 15:
                    legal_principles.append(clean_principle)
        
        # Extract key facts
        fact_indicators = ['fact', 'evidence', 'testimony', 'witness', 'occurred', 'happened']
        sentences = re.split(r'[.!?]+', text)
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) > 30 and any(indicator in sentence.lower() for indicator in fact_indicators):
                key_facts.append(sentence)
            if len(key_facts) >= 10:
                break
        
        return CaseLawAnalysis(
            parties=parties,  # New field with extracted parties
            case_name=case_name,
            court=court,
            date_decided=date_decided,
            citations=citations,
            holding=holding,
            key_facts=key_facts[:10],
            legal_principles=legal_principles[:15]
        )

    def analyze_regulation(self, text: str) -> RegulationAnalysis:
        """Enhanced regulation analysis with comprehensive party extraction."""
        # Extract parties using the new method
        parties = self.extract_parties_from_text(text, 'regulation')
        
        regulation_number = None
        effective_date = None
        agency = None
        scope = []
        requirements = []
        penalties = []
        
        # Extract regulation number
        for pattern in self.regulation_patterns['regulation_number']:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                regulation_number = match.group(1).strip()
                break
        
        # Extract effective date
        for pattern in self.regulation_patterns['effective_date']:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                effective_date = match.group(1).strip()
                break
        
        # Extract requirements
        for pattern in self.regulation_patterns['requirements']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                clean_req = match.strip()
                if len(clean_req) > 10:
                    requirements.append(clean_req)
        
        # Extract penalties
        for pattern in self.regulation_patterns['penalties']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                clean_penalty = match.strip()
                if clean_penalty:
                    penalties.append(clean_penalty)
        
        # Identify agency
        agencies = ['EPA', 'FDA', 'SEC', 'FTC', 'OSHA', 'DOT', 'FCC', 'Treasury', 'Commerce']
        for agency_name in agencies:
            if agency_name in text:
                agency = agency_name
                break
        
        return RegulationAnalysis(
            parties=parties,  # New field with extracted parties
            regulation_number=regulation_number,
            effective_date=effective_date,
            agency=agency,
            scope=scope,
            requirements=requirements[:20],
            penalties=penalties[:10]
        )

    def extract_entities(self, text: str) -> List[EntityExtraction]:
        """Extract entities with improved patterns and confidence scoring."""
        entities = []
        
        # Money amounts with context
        money_pattern = r'\$[\d,]+(?:\.\d{2})?(?:\s+(?:million|billion|thousand|USD|dollars?))?'
        for match in re.finditer(money_pattern, text, re.IGNORECASE):
            context_start = max(0, match.start() - 50)
            context_end = min(len(text), match.end() + 50)
            context = text[context_start:context_end].strip()
            entities.append(EntityExtraction(
                type='money',
                value=match.group().strip(),
                context=context,
                confidence=0.9
            ))
        
        # Dates with various formats
        date_patterns = [
            (r'\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}', 0.8),
            (r'[A-Za-z]+\s+\d{1,2},?\s+\d{4}', 0.9),
            (r'\d{1,2}(?:st|nd|rd|th)\s+(?:day\s+of\s+)?[A-Za-z]+,?\s+\d{4}', 0.85),
        ]
        
        for pattern, confidence in date_patterns:
            for match in re.finditer(pattern, text):
                context_start = max(0, match.start() - 30)
                context_end = min(len(text), match.end() + 30)
                context = text[context_start:context_end].strip()
                entities.append(EntityExtraction(
                    type='date',
                    value=match.group().strip(),
                    context=context,
                    confidence=confidence
                ))
        
        # Organization names
        org_patterns = [
            (r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*(?:\s+(?:Inc|LLC|Corp|Corporation|Company|Co|Ltd))\.?\b', 0.9),
            (r'\b(?:The\s+)?[A-Z][a-zA-Z\s&]+(?:Corporation|Company|LLC|Inc|Ltd|Co)\b', 0.85),
        ]
        
        for pattern, confidence in org_patterns:
            for match in re.finditer(pattern, text):
                context_start = max(0, match.start() - 30)
                context_end = min(len(text), match.end() + 30)
                context = text[context_start:context_end].strip()
                entities.append(EntityExtraction(
                    type='organization',
                    value=match.group().strip(),
                    context=context,
                    confidence=confidence
                ))
        
        # Legal citations
        citation_patterns = [
            (r'\d+\s+[A-Za-z\.]+\s+\d+(?:\s+\(\d{4}\))?', 0.95),
            (r'\d+\s+U\.S\.C?\.?\s+(?:§\s*)?\d+', 0.9),
        ]
        
        for pattern, confidence in citation_patterns:
            for match in re.finditer(pattern, text):
                context_start = max(0, match.start() - 40)
                context_end = min(len(text), match.end() + 40)
                context = text[context_start:context_end].strip()
                entities.append(EntityExtraction(
                    type='legal_citation',
                    value=match.group().strip(),
                    context=context,
                    confidence=confidence
                ))
        
        # Person names (simple heuristic)
        person_pattern = r'\b[A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b'
        for match in re.finditer(person_pattern, text):
            name = match.group().strip()
            if not any(word in name.lower() for word in ['the', 'court', 'state', 'united', 'page', 'section']):
                context_start = max(0, match.start() - 30)
                context_end = min(len(text), match.end() + 30)
                context = text[context_start:context_end].strip()
                entities.append(EntityExtraction(
                    type='person',
                    value=name,
                    context=context,
                    confidence=0.7
                ))
        
        # Remove duplicates and sort by confidence
        unique_entities = {}
        for entity in entities:
            key = (entity.type, entity.value.lower())
            if key not in unique_entities or entity.confidence > unique_entities[key].confidence:
                unique_entities[key] = entity
        
        return sorted(unique_entities.values(), key=lambda x: x.confidence, reverse=True)

    def generate_summary(self, text: str, doc_type: str) -> str:
        """Generate intelligent summary with robust error handling."""
        try:
            clean_text = self.preprocess_legal_text(text)
        except Exception as e:
            logger.warning(f"Text preprocessing failed: {str(e)}")
            clean_text = text
        
        if len(clean_text.split()) < 30:
            return clean_text[:500] + ("..." if len(clean_text) > 500 else "")
        
        if len(clean_text.split()) > 800:
            logger.info("Using chunked summarization for long document")
            return self.summarize_long_document(clean_text)
        
        try:
            from src.nlp_models import summarizer
            summary = summarizer(
                clean_text,
                max_length=200,
                min_length=50,
                do_sample=False,
                truncation=True
            )
            return summary[0]['summary_text'] if summary else self._keyword_summary(clean_text, doc_type)
        except Exception as e:
            logger.error(f"AI summarization failed: {str(e)}")
            return self._keyword_summary(clean_text, doc_type)

    def preprocess_legal_text(self, text: str) -> str:
        """Remove common legal boilerplate before processing."""
        boilerplate = [
            "all rights reserved",
            "confidential",
            r"page \d+ of \d+",
            "draft",
            "privileged and confidential",
            r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",
            r"\b\w+@\w+\.\w+\b"
        ]
        
        for phrase in boilerplate:
            text = re.sub(phrase, "", text, flags=re.IGNORECASE)
        return " ".join(text.split())

    def summarize_long_document(self, text: str, max_chunk: int = 500) -> str:
        """Chunk long documents for more reliable summarization."""
        try:
            from src.nlp_models import summarizer
            words = text.split()
            chunks = [" ".join(words[i:i+max_chunk]) for i in range(0, len(words), max_chunk)]
            summaries = []
            
            for chunk in chunks:
                result = summarizer(chunk, max_length=150, min_length=30, do_sample=False)
                if result and isinstance(result, list):
                    summaries.append(result[0]['summary_text'])
            
            return " ".join(summaries) if summaries else text[:1000] + "... [truncated]"
        except Exception as e:
            logger.error(f"Chunked summarization failed: {str(e)}")
            return text[:1000] + "... [summary failed]"

    def _keyword_summary(self, text: str, doc_type: str) -> str:
        """Keyword-based fallback summary method."""
        clean_text = text.strip()
        if not clean_text:
            return "No content available for summarization."
        
        logger.info("Using keyword-based fallback summary")
        try:
            sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', clean_text) if len(s.strip()) > 20]
            if not sentences:
                return clean_text[:500] + "..." if len(clean_text) > 500 else clean_text
            
            key_phrases = {
                'contract': ['agreement', 'party', 'shall', 'obligation', 'termination', 'payment'],
                'brief': ['court', 'plaintiff', 'defendant', 'motion', 'relief', 'argue'],
                'case_law': ['held', 'court', 'opinion', 'judge', 'appeal', 'reverse'],
                'regulation': ['section', 'shall', 'require', 'prohibit', 'penalty']
            }.get(doc_type, [])
            
            scored = []
            for i, s in enumerate(sentences[:100]):
                score = 0
                s_lower = s.lower()
                
                if i < 5: score += 3
                elif i < 10: score += 1
                
                score += sum(2 for phrase in key_phrases if phrase in s_lower)
                
                words = s.split()
                if 10 <= len(words) <= 30: score += 1
                
                scored.append((s, score))
            
            scored.sort(key=lambda x: (-x[1], sentences.index(x[0])))
            selected = [s for s, _ in scored[:min(5, len(scored))]]
            selected.sort(key=lambda x: sentences.index(x))
            
            summary = " ".join(selected)
            return summary if summary else clean_text[:500] + "..."
            
        except Exception as fallback_error:
            logger.error(f"Keyword fallback failed: {fallback_error}")
            return clean_text[:500] + "..." if len(clean_text) > 500 else clean_text


