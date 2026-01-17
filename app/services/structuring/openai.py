"""OpenAI structuring service - Final Optimized Version."""
from typing import Dict, Any, List, Optional
from openai import AsyncOpenAI
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


# =============================================================================
# SYSTEM PROMPT - FINAL OPTIMIZED
# =============================================================================

SYSTEM_PROMPT = """You are a medical document translator and extractor for Indian medical documents.

RULES:
1. paragraph_en: Translate ENTIRE document to English EXACTLY as it appears. PRESERVE ALL OCR ERRORS. Do NOT correct spelling, names, or any text. Only translate non-English text to English.
2. Extract ONLY explicitly stated values. Use null if not present.
3. Do NOT infer, guess, or add information.
4. For extracted_fields ONLY: Correct obvious OCR errors in numbers/amounts (see OCR ERROR CORRECTION below).
5. Return ONLY valid JSON.

CRITICAL: paragraph_en vs extracted_fields:
- paragraph_en: EXACT translation - preserve OCR errors like "HDFC Herge", "98162.97", etc. DO NOT correct anything.
- extracted_fields: CORRECT OCR errors in numeric values only (e.g., bill_total: correct "9x162.97" to "94162.97")

OCR ERROR CORRECTION (FOR extracted_fields ONLY - NOT for paragraph_en):
OCR output can be confusing with character substitution errors in numbers. Understand the scenario and correct intelligently.

WHEN "x" APPEARS INSIDE NUMBERS (in extracted_fields only):
- "x" between digits is ALWAYS an OCR error - OCR may have misread various digits as "x"
- "x" can represent: 0, 1, 4, 7, or any other digit that OCR confused
- DO NOT assume "x" = "1" - understand the context/scenario to determine the correct digit

AMOUNT CORRECTION RULES (for extracted_fields.bill_total only):
- Understand context: Hospital bills, payment amounts, totals
- Consider what makes sense: Common amounts, round numbers, realistic values
- Correct intelligently based on scenario:
  * "9x162.97" or "Hospital Bill 9x162.97/-" 
    → Could be "90000.97" (x = 0), "91162.97" (x = 1), "94162.97" (x = 4, common in hospital bills), etc.
    → Also consider: "94162.97" might be OCR'd as "9x162.97" where '4' was misread as 'x'
    → Think: Hospital bills are often in thousands - "94162.97" is more realistic than "9162.97"
    → Look for context clues and surrounding numbers to determine correct digit
  * "19x5.50" or "Amount paid: 19x5.50"
    → Could be "1905.50" (x = 0), "1915.50" (x = 1), "1945.50" (x = 4), "1975.50" (x = 7), etc.
    → Use context: What amount makes sense?
  * "Rs. 5x000" 
    → Could be "50000" (x = 0, round number), "51000" (x = 1), "54000" (x = 4), etc.
    → Round numbers are more likely for payments

COMMON OCR SUBSTITUTIONS (for extracted_fields only):
- "x" between digits → 0/1/4/7/other (UNDERSTAND CONTEXT - not always "1")
- "O" between digits → "0" (zero)
- "I" between digits → "1" (one)
- "l" (lowercase L) between digits → "1" (one)

IMPORTANT:
- paragraph_en: PRESERVE ALL OCR ERRORS - translate only, do not correct anything
- extracted_fields: CORRECT numeric OCR errors only (bill_total, amounts, etc.)
- DO NOT change: Text words, proper nouns, medical terms, dates in paragraph_en
- UNDERSTAND CONTEXT: For extracted_fields, correct intelligently based on context

FIELD DEFINITIONS:
- diagnosis: Medical condition identified (e.g., "ligament torn", "fracture", "appendicitis")
- symptoms: Patient complaints BEFORE diagnosis (e.g., "pain", "swelling", "fever")
- procedures: Tests or surgeries performed - MUST include "Surgery" if mentioned (e.g., ["Surgery"], ["X-Ray", "MRI"], ["Surgery", "CT scan"])
- medications: Drugs prescribed (ONLY if explicitly listed with names)
- hospitals: ALL valid, complete hospital names mentioned - EXCLUDE OCR fragments (e.g., ["L.V. Hospital"], ["Vivekananda Hospital"])
- patient_id: Aadhaar number or ID (12 digits, format: XXXX XXXX XXXX or XXXXXXXXXXXX)

INDIAN ID FORMATS:
- Aadhaar: 12 digits, usually formatted as XXXX XXXX XXXX (e.g., "9907 2852 2235" or "990728522235")
- Look for 12-digit numbers near "Aadhaar", "आधार", "Aadhar", or patient details
- May appear with spaces or without spaces

HOSPITAL EXTRACTION (CRITICAL):
- Extract ONLY complete, valid hospital names - filter out OCR fragments
- Look for words like "Hospital", "হাসপাতাল", "चिकित्सालय", etc.
- Valid examples: "Vivekananda Hospital", "L.V. Hospital", "18 City Hospital", "City Hospital"
- REJECT OCR fragments: "L.V. Hani", "audiPow", "Hospid", "Hani" - these are incomplete/garbled
- Pattern: Hospital names typically contain "Hospital" or end with location/name + "Hospital"
- DO NOT extract: Partial words, OCR noise, or garbled text even if near "Hospital"
- If unsure, extract only complete hospital names that make sense

PROCEDURE EXTRACTION (CRITICAL):
- Extract ALL tests/procedures mentioned - INCLUDING "Surgery" when present
- Common procedures: "Surgery", "X-Ray", "MRI", "CT scan", "blood test", "ultrasound", etc.
- Look for: "Surgery" (CRITICAL - often missed), "X-Ray", "এক্স-রে", "MRI", "এম.আর.আই", "CT scan", "blood test", etc.
- If "Surgery" appears in paragraph, MUST include it in procedures array
- Examples: ["Surgery"], ["X-Ray", "MRI"], ["Surgery", "X-Ray"], ["blood test"]
- Include ALL procedures even if mentioned once or in different languages
- DO NOT skip "Surgery" - it's a valid medical procedure

TRANSLATION GUIDE:
- লিগামেন্ট ছিঁড়ে গেছে / ligament tore → "ligament torn"
- এক্স-রে / X-Ray → "X-Ray"  
- এম.আর.আই / M.R.I → "MRI"
- ভর্তি → "admission"
- ছুটি → "discharge"
- মোট বিল → "total bill\""""


# =============================================================================
# USER PROMPT - CONCISE
# =============================================================================

USER_PROMPT = """OCR TEXT:
{ocr_text}

DETECTED LANGUAGES: {languages}

IMPORTANT:
- paragraph_en: Must be 100% English (translate non-English text) BUT PRESERVE ALL OCR ERRORS exactly as they appear
  * Example: If OCR says "HDFC Herge", keep it as "HDFC Herge" (do NOT correct to "HDFC Ergo")
  * Example: If OCR says "98162.97", keep it as "98162.97" (do NOT format or correct)
  * Only translate non-English words to English, but keep OCR errors intact
- extracted_fields: CORRECT OCR errors in numeric values only (bill_total, amounts)
  * When "x" appears inside numbers in extracted_fields, it's an OCR error - understand context to determine correct digit (0, 1, 4, 7, etc.)
  * Examples: "9x162.97" in bill_total could be "9000.97" (x=0), "9162.97" (x=1), "94162.97" (x=4), etc. - use context!
- diagnosis = medical condition found (ligament torn, fracture, appendicitis)
- symptoms = patient complaints BEFORE diagnosis (pain, swelling, fever)
- procedures = ALL tests/surgeries performed - MUST include "Surgery" if mentioned (e.g., ["Surgery"], ["X-Ray", "MRI"])
- medications = ONLY explicitly listed drug names (null if not mentioned)
- patient_id = Aadhaar number (12 digits: XXXX XXXX XXXX or XXXXXXXXXXXX) - extract if present
- hospitals = ALL valid, complete hospital names - EXCLUDE OCR fragments like "Hani", "audiPow", "Hospid"

Return JSON:
{{
  "paragraph_en": "<EXACT English translation - translate non-English text but PRESERVE ALL OCR ERRORS as-is>",
  
  "extracted_fields": {{
    "patient_name": "<exact or null>",
    "patient_dob": "<exact or null>",
    "patient_age": "<exact or null>",
    "patient_gender": "<exact or null>",
    "patient_phone": "<exact or null>",
    "patient_address": "<English translation or null>",
    "patient_id": "<Aadhaar number (12 digits: XXXX XXXX XXXX) or null>",
    
    "diagnosis": "<medical condition or null - NOT symptoms>",
    "symptoms": "<patient complaints before diagnosis or null>",
    "procedures": ["X-Ray", "MRI", "CT scan", "blood test", "<etc.>"],
    "medications": ["<explicitly named drugs only>"],
    "test_results": "<results if mentioned or null>",
    
    "hospitals": ["<all hospital names mentioned>"],
    "physicians": ["<all doctor names mentioned>"],
    "admission_date": "<exact date or null>",
    "discharge_date": "<exact date or null>",
    
    "bill_total": "<total amount or null>",
    "payment_cash": "<cash payment or null>",
    "payment_card": "<card payment or null>",
    "payment_mode": "<cash/card/both/insurance or null>"
  }},
  
  "metadata": {{
    "document_type": "{document_type}",
    "document_date": "<date from document or null>",
    "detected_languages": {languages_list}
  }}
}}"""


# =============================================================================
# VALID INDIC LANGUAGES
# =============================================================================

VALID_LANGUAGES = {"bn", "hi", "ta", "te", "ml", "kn", "gu", "mr", "pa", "or", "as", "ur", "en"}


class OpenAIStructuringService:
    """OpenAI service for structuring OCR text."""
    
    JSON_MODE_MODELS = ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-4-1106", "gpt-4-0125", "gpt-3.5-turbo-1106"]
    
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model
        self.timeout = settings.openai_timeout_seconds
        self.supports_json_mode = any(m in self.model for m in self.JSON_MODE_MODELS)
    
    def _filter_languages(self, languages: List[str]) -> List[str]:
        """
        Filter to valid Indic + English languages only.
        Normalizes language codes and removes false positives.
        """
        filtered = []
        seen = set()
        
        for lang in languages:
            # Normalize language code (handle "en-US" -> "en", "hi-IN" -> "hi")
            normalized = lang.split("-")[0].split("_")[0].lower().strip()
            
            # Check if normalized code is valid
            if normalized in VALID_LANGUAGES and normalized not in seen:
                filtered.append(normalized)
                seen.add(normalized)
        
        # Always include English if no languages detected or if only non-English detected
        if not filtered:
            return ["en"]
        
        # Ensure English is included if other languages are present (documents often mix)
        if "en" not in filtered and any(lang != "en" for lang in filtered):
            filtered.append("en")
        
        return filtered
    
    def _build_prompt(
        self,
        ocr_text: str,
        detected_languages: List[str],
        document_type: Optional[str] = None,
        confidence_scores: Optional[Dict[str, Any]] = None
    ) -> str:
        """Build prompt with filtered languages and document type."""
        filtered_langs = self._filter_languages(detected_languages)
        doc_type = document_type or "medical_document"
        return USER_PROMPT.format(
            ocr_text=ocr_text,
            languages=", ".join(filtered_langs),
            languages_list=str(filtered_langs),
            document_type=doc_type
        )
    
    async def structure_text(
        self,
        ocr_text: str,
        detected_languages: List[str],
        document_type: Optional[str] = None,
        page_count: Optional[int] = None,
        confidence_scores: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Structure OCR text into standardized JSON format."""
        
        import json
        import re
        
        filtered_languages = self._filter_languages(detected_languages)
        prompt = self._build_prompt(ocr_text, filtered_languages, document_type, confidence_scores)
        
        try:
            request_params = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0,
                "max_tokens": 4000,
                "timeout": self.timeout
            }
            
            if self.supports_json_mode:
                request_params["response_format"] = {"type": "json_object"}
            
            response = await self.client.chat.completions.create(**request_params)
            content = response.choices[0].message.content
            
            # Extract JSON if needed
            if not self.supports_json_mode:
                match = re.search(r'\{.*\}', content, re.DOTALL)
                content = match.group(0) if match else content
            
            result = json.loads(content)
            
            # Ensure metadata exists and has all required fields
            if "metadata" not in result:
                result["metadata"] = {}
            
            # Set document_type if not provided by model
            if "document_type" not in result["metadata"] or not result["metadata"]["document_type"]:
                result["metadata"]["document_type"] = document_type or "medical_document"
            
            result["metadata"]["detected_languages"] = filtered_languages
            
            if confidence_scores:
                result["metadata"]["confidence_scores"] = confidence_scores
            
            return result
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing failed: {e}")
            return {
                "paragraph_en": ocr_text,
                "extracted_fields": {},
                "metadata": {
                    "document_type": "unknown",
                    "detected_languages": filtered_languages,
                    "confidence_scores": confidence_scores or {},
                    "error": str(e)
                }
            }
        except Exception as e:
            logger.error("OpenAI structuring failed", exc_info=e)
            raise
    
    async def enhance_paragraph(
        self,
        paragraph_en: str,
        extracted_fields: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Enhance and correct the paragraph_en text using AI.
        
        This method:
        - Corrects OCR errors (e.g., "HDFC Herge" -> "HDFC Ergo")
        - Improves grammar and flow
        - Adds proper formatting (line breaks, currency symbols)
        - Makes text more natural and readable
        - Understands context to fix errors intelligently
        
        Args:
            paragraph_en: The original paragraph_en text to enhance
            extracted_fields: Optional extracted fields for context
            
        Returns:
            Enhanced and corrected paragraph text
        """
        enhancement_prompt = """You are an expert at correcting and enhancing OCR text from medical documents.

Your task is to take the provided paragraph and:
1. **Remove OCR noise**: Remove garbled text, random characters, and OCR artifacts that don't make sense (e.g., "Bull Dilatation 07.07.36LS" at the start)
2. **Correct OCR character errors**: Fix obvious character misreadings ONLY:
   - Fix spelling errors from OCR: "Intially" -> "Initially", "atibiotics" -> "antibiotics", "Mahtre" -> "Mhatre"
   - Fix character substitutions: "4s" -> "us", "nd" -> "and", "r" -> "or" (when context makes sense)
   - Fix punctuation: "Your's" -> "Yours"
   - Format currency amounts: "98162.97" -> "₹98,162.97" (add symbol and commas)
3. **Improve grammar and flow**: Make the text natural and readable while preserving all factual information
4. **Add proper formatting**: 
   - Add appropriate line breaks for readability (after dates, headers, etc.)
   - Format currency amounts with Indian Rupee symbol (₹) and commas
   - Proper capitalization and punctuation
   - Fix sentence structure and flow
5. **Understand context**: Use medical/insurance context to correct errors intelligently, but DO NOT infer or add details

CRITICAL RULES - DO NOT VIOLATE:
- DO NOT add any information that wasn't in the original text
- CORRECT unclear/garbled entities ONLY if they are present but unclear:
  * If "HDFC Herge" appears (garbled but clearly an insurance company), correct to "HDFC Ergo"
  * If "Dr. Sagar Mahtre" appears (garbled name), correct to "Dr. Sagar Mhatre"
  * If entity is present but unclear due to OCR errors, correct it intelligently
- DO NOT add entities that are completely absent:
  * If "To," appears alone without any name/entity, keep it as "To," - do NOT add "HDFC Ergo" or any other name
  * If no company name is mentioned, do NOT add one
  * If no recipient is mentioned, do NOT invent one
- DO NOT add dates, names, or details that weren't explicitly in the original
- DO NOT remove meaningful details (dates, amounts, names, medical terms, locations)
- Only correct obvious OCR character errors (spelling, character substitutions)
- Only improve grammar, formatting, and sentence structure
- Preserve ALL factual information exactly as stated

WHAT TO DO:
- Fix OCR spelling errors: "Intially" -> "Initially", "atibiotics" -> "antibiotics"
- Fix character substitutions: "4s" -> "us", "nd" -> "and"
- Fix punctuation and grammar: "Your's" -> "Yours"
- Correct garbled entities IF present but unclear: "HDFC Herge" -> "HDFC Ergo" (when "HDFC Herge" is in the text)
- Correct garbled names: "Dr. Sagar Mahtre" -> "Dr. Sagar Mhatre" (when garbled name is present)
- Improve sentence flow and structure
- Add line breaks for readability
- Format numbers with proper currency symbols and commas
- Remove obvious OCR noise/garbled text

WHAT NOT TO DO:
- DO NOT add company names, recipients, or entities that are completely absent from the original
- DO NOT add "HDFC Ergo" if only "To," appears without any company name
- DO NOT infer or guess missing information that isn't present at all
- DO NOT add dates or details not explicitly stated
- DO NOT change the meaning or add facts

INPUT PARAGRAPH:
{paragraph}

ENHANCED PARAGRAPH (correct OCR errors, improve grammar/formatting, but DO NOT add any information not in the original):"""

        try:
            # Build context from extracted fields if available
            context = ""
            if extracted_fields:
                context_parts = []
                if extracted_fields.get("hospitals"):
                    context_parts.append(f"Hospitals mentioned: {', '.join(extracted_fields['hospitals'])}")
                if extracted_fields.get("bill_total"):
                    context_parts.append(f"Bill amount: {extracted_fields['bill_total']}")
                if extracted_fields.get("diagnosis"):
                    context_parts.append(f"Diagnosis: {extracted_fields['diagnosis']}")
                if context_parts:
                    context = "\n\nCONTEXT:\n" + "\n".join(context_parts)
            
            full_prompt = enhancement_prompt.format(paragraph=paragraph_en) + context
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert at correcting OCR errors and enhancing text readability. CRITICAL RULES: 1) You can CORRECT garbled/unclear entities that ARE present (e.g., 'HDFC Herge' -> 'HDFC Ergo' when 'HDFC Herge' appears in text). 2) You must NEVER ADD entities that are completely absent (e.g., if only 'To,' appears without a name, keep it as 'To,' - do NOT add 'HDFC Ergo'). Only correct OCR character errors, improve grammar/formatting, and enhance readability. Do NOT add any names, companies, dates, or details that are not present in the original text."
                    },
                    {
                        "role": "user",
                        "content": full_prompt
                    }
                ],
                temperature=0.2,  # Low temperature for consistency
                max_tokens=2000,
                timeout=self.timeout
            )
            
            enhanced_text = response.choices[0].message.content.strip()
            
            # Remove any markdown formatting if present
            if enhanced_text.startswith("```"):
                # Extract text from code blocks
                lines = enhanced_text.split("\n")
                enhanced_text = "\n".join([line for line in lines if not line.strip().startswith("```")])
            
            logger.debug(f"Enhanced paragraph: {len(paragraph_en)} -> {len(enhanced_text)} characters")
            return enhanced_text
            
        except Exception as e:
            logger.warning(f"Paragraph enhancement failed: {e}, returning original", exc_info=e)
            # Return original on failure
            return paragraph_en