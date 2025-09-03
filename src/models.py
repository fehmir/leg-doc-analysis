# src/models.py - Updated with parties field in all analysis types
from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from datetime import datetime

class DocumentMetadata(BaseModel):
    filename: str
    document_type: str
    mime_type: str
    word_count: int
    page_count: Optional[int] = None
    processing_time: float
    processed_at: datetime = Field(default_factory=datetime.now)

class ContractAnalysis(BaseModel):
    parties: List[str] = Field(default_factory=list, description="Identified parties to the contract")
    key_dates: List[Dict[str, str]] = Field(default_factory=list, description="Important dates found in the contract")
    obligations: List[str] = Field(default_factory=list, description="Key obligations and responsibilities")
    termination_clauses: List[str] = Field(default_factory=list, description="Termination conditions")
    governing_law: Optional[str] = Field(None, description="Governing law jurisdiction")
    dispute_resolution: Optional[str] = Field(None, description="Dispute resolution mechanism")
    payment_terms: List[str] = Field(default_factory=list, description="Payment related terms")

class BriefAnalysis(BaseModel):
    parties: List[str] = Field(default_factory=list, description="Identified parties mentioned in the brief")
    case_citations: List[str] = Field(default_factory=list, description="Legal case citations")
    legal_issues: List[str] = Field(default_factory=list, description="Legal issues presented")
    arguments: List[str] = Field(default_factory=list, description="Key arguments made")
    relief_sought: List[str] = Field(default_factory=list, description="Relief or remedies requested")
    jurisdiction: Optional[str] = Field(None, description="Court jurisdiction")

class CaseLawAnalysis(BaseModel):
    parties: List[str] = Field(default_factory=list, description="Parties involved in the case")
    case_name: Optional[str] = Field(None, description="Name of the case")
    court: Optional[str] = Field(None, description="Court that decided the case")
    date_decided: Optional[str] = Field(None, description="Date the case was decided")
    citations: List[str] = Field(default_factory=list, description="Case citations")
    holding: Optional[str] = Field(None, description="Court's holding/decision")
    key_facts: List[str] = Field(default_factory=list, description="Important facts of the case")
    legal_principles: List[str] = Field(default_factory=list, description="Legal principles established")

class RegulationAnalysis(BaseModel):
    parties: List[str] = Field(default_factory=list, description="Regulated parties, entities, or subjects mentioned")
    regulation_number: Optional[str] = Field(None, description="Regulation identifier")
    effective_date: Optional[str] = Field(None, description="When regulation takes effect")
    agency: Optional[str] = Field(None, description="Regulatory agency")
    scope: List[str] = Field(default_factory=list, description="Scope of regulation")
    requirements: List[str] = Field(default_factory=list, description="Regulatory requirements")
    penalties: List[str] = Field(default_factory=list, description="Penalties for non-compliance")

class EntityExtraction(BaseModel):
    type: str = Field(description="Type of entity (e.g., money, date, organization)")
    value: str = Field(description="The extracted entity value")
    context: str = Field(description="Surrounding context of the entity")
    confidence: Optional[float] = Field(None, description="Confidence score for extraction")

class DocumentAnalysisResult(BaseModel):
    metadata: DocumentMetadata
    document_classification: str = Field(description="Classified document type")
    confidence_score: float = Field(description="Classification confidence score")
    extracted_text: str = Field(description="Full extracted text (truncated for API response)")
    contract_analysis: Optional[ContractAnalysis] = None
    brief_analysis: Optional[BriefAnalysis] = None
    case_law_analysis: Optional[CaseLawAnalysis] = None
    regulation_analysis: Optional[RegulationAnalysis] = None
    key_entities: List[EntityExtraction] = Field(default_factory=list, description="Extracted entities")
    summary: str = Field(description="Generated document summary")
    language: str = Field(default="unknown", description="Detected language of the document")
    ai_summary: str = Field(default="", description="AI-generated abstractive summary")

class AnalysisRequest(BaseModel):
    """Request model for batch analysis or configuration"""
    include_full_text: bool = Field(default=False, description="Include full extracted text in response")
    max_entities: int = Field(default=50, description="Maximum number of entities to return")
    analysis_types: List[str] = Field(default_factory=lambda: ["all"], description="Types of analysis to perform")

class ErrorResponse(BaseModel):
    error: str
    detail: str
    timestamp: datetime = Field(default_factory=datetime.now)