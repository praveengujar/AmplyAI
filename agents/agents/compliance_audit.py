"""
Brand Compliance Audit Agent
Implements computer vision-powered brand compliance checks
Validates generated content against brand guidelines before publishing
"""

import asyncio
from typing import Dict, Any, List, Optional, Tuple
import cv2
import numpy as np
from PIL import Image, ImageDraw
import requests
from io import BytesIO
import base64
import colorsys
import structlog

from google.cloud import vision
from azure.cognitiveservices.vision.computervision import ComputerVisionClient
from azure.cognitiveservices.vision.computervision.models import OperationStatusCodes
from msrest.authentication import CognitiveServicesCredentials

from core.config import AgentConfig
from agents.base_agent import BaseAgent
from services.brand_guidelines import BrandGuidelinesService

logger = structlog.get_logger()


class ColorAnalyzer:
    """Computer vision-based color analysis for brand compliance"""

    @staticmethod
    def extract_dominant_colors(image_array: np.ndarray, k: int = 5) -> List[Tuple[int, int, int]]:
        """Extract dominant colors from image using K-means clustering"""
        try:
            # Reshape image to be a list of pixels
            data = image_array.reshape((-1, 3))
            data = np.float32(data)

            # Apply K-means clustering
            criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
            _, labels, centers = cv2.kmeans(data, k, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)

            # Convert back to uint8 and return dominant colors
            centers = np.uint8(centers)
            dominant_colors = [tuple(color) for color in centers]

            return dominant_colors

        except Exception as e:
            logger.error("Color extraction failed", error=str(e))
            return []

    @staticmethod
    def color_distance(color1: Tuple[int, int, int], color2: Tuple[int, int, int]) -> float:
        """Calculate Euclidean distance between two RGB colors"""
        return np.sqrt(sum((c1 - c2) ** 2 for c1, c2 in zip(color1, color2)))

    @staticmethod
    def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
        """Convert hex color to RGB tuple"""
        hex_color = hex_color.lstrip('#')
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

    @classmethod
    def check_color_compliance(
        cls,
        image_colors: List[Tuple[int, int, int]],
        brand_colors: List[Dict[str, Any]],
        tolerance: float = 30.0
    ) -> Dict[str, Any]:
        """Check if image colors comply with brand guidelines"""
        try:
            compliant_colors = []
            non_compliant_colors = []

            # Convert brand colors to RGB
            brand_rgb_colors = []
            for brand_color in brand_colors:
                if brand_color.get('hex'):
                    rgb = cls.hex_to_rgb(brand_color['hex'])
                    brand_rgb_colors.append({
                        'name': brand_color.get('name', 'Unnamed'),
                        'rgb': rgb,
                        'hex': brand_color['hex']
                    })

            # Check each image color against brand colors
            for img_color in image_colors:
                closest_brand_color = None
                min_distance = float('inf')

                for brand_color in brand_rgb_colors:
                    distance = cls.color_distance(img_color, brand_color['rgb'])
                    if distance < min_distance:
                        min_distance = distance
                        closest_brand_color = brand_color

                if min_distance <= tolerance:
                    compliant_colors.append({
                        'image_color': img_color,
                        'brand_color': closest_brand_color,
                        'distance': min_distance
                    })
                else:
                    non_compliant_colors.append({
                        'image_color': img_color,
                        'closest_brand_color': closest_brand_color,
                        'distance': min_distance
                    })

            # Calculate compliance score
            total_colors = len(image_colors)
            compliant_count = len(compliant_colors)
            compliance_score = compliant_count / total_colors if total_colors > 0 else 0.0

            return {
                'compliance_score': compliance_score,
                'compliant_colors': compliant_colors,
                'non_compliant_colors': non_compliant_colors,
                'total_colors_analyzed': total_colors,
                'brand_colors_matched': len(set(c['brand_color']['name'] for c in compliant_colors))
            }

        except Exception as e:
            logger.error("Color compliance check failed", error=str(e))
            return {'compliance_score': 0.0, 'error': str(e)}


class LogoDetector:
    """Computer vision-based logo detection and validation"""

    def __init__(self):
        # Initialize Google Cloud Vision client
        self.vision_client = vision.ImageAnnotatorClient()

        # Initialize Azure Computer Vision client if credentials available
        self.azure_client = None
        if AgentConfig.AZURE_CV_ENDPOINT and AgentConfig.AZURE_CV_KEY:
            self.azure_client = ComputerVisionClient(
                AgentConfig.AZURE_CV_ENDPOINT,
                CognitiveServicesCredentials(AgentConfig.AZURE_CV_KEY)
            )

    async def detect_logos(self, image_url: str) -> Dict[str, Any]:
        """Detect logos in image using multiple CV services"""
        try:
            results = {
                'logos_detected': [],
                'confidence_scores': [],
                'detection_method': []
            }

            # Try Google Cloud Vision first
            google_results = await self._detect_logos_google(image_url)
            if google_results:
                results['logos_detected'].extend(google_results['logos'])
                results['confidence_scores'].extend(google_results['scores'])
                results['detection_method'].extend(['google'] * len(google_results['logos']))

            # Try Azure Computer Vision as backup
            if self.azure_client:
                azure_results = await self._detect_logos_azure(image_url)
                if azure_results:
                    results['logos_detected'].extend(azure_results['logos'])
                    results['confidence_scores'].extend(azure_results['scores'])
                    results['detection_method'].extend(['azure'] * len(azure_results['logos']))

            return results

        except Exception as e:
            logger.error("Logo detection failed", error=str(e))
            return {'logos_detected': [], 'error': str(e)}

    async def _detect_logos_google(self, image_url: str) -> Optional[Dict[str, Any]]:
        """Detect logos using Google Cloud Vision"""
        try:
            # Load image from URL
            response = requests.get(image_url)
            image = vision.Image(content=response.content)

            # Perform logo detection
            response = self.vision_client.logo_detection(image=image)
            logos = response.logo_annotations

            if response.error.message:
                raise Exception(f'Google Vision API error: {response.error.message}')

            results = {
                'logos': [logo.description for logo in logos],
                'scores': [logo.score for logo in logos]
            }

            return results

        except Exception as e:
            logger.error("Google logo detection failed", error=str(e))
            return None

    async def _detect_logos_azure(self, image_url: str) -> Optional[Dict[str, Any]]:
        """Detect logos using Azure Computer Vision"""
        try:
            # Analyze image for brands/logos
            analysis = self.azure_client.analyze_image_by_domain(
                model="landmarks",
                url=image_url
            )

            logos = []
            scores = []

            if hasattr(analysis, 'result') and analysis.result:
                landmarks = analysis.result.get('landmarks', [])
                for landmark in landmarks:
                    logos.append(landmark.get('name', 'Unknown'))
                    scores.append(landmark.get('confidence', 0.0))

            return {'logos': logos, 'scores': scores}

        except Exception as e:
            logger.error("Azure logo detection failed", error=str(e))
            return None

    def validate_logo_usage(
        self,
        detected_logos: List[str],
        approved_logos: List[str],
        confidence_scores: List[float],
        min_confidence: float = 0.7
    ) -> Dict[str, Any]:
        """Validate detected logos against approved brand logos"""
        try:
            validation_results = {
                'approved_logos_found': [],
                'unapproved_logos_found': [],
                'logo_compliance_score': 0.0,
                'issues': []
            }

            high_confidence_logos = [
                logo for logo, score in zip(detected_logos, confidence_scores)
                if score >= min_confidence
            ]

            # Check each detected logo
            for logo in high_confidence_logos:
                logo_lower = logo.lower()
                approved_match = any(
                    approved.lower() in logo_lower or logo_lower in approved.lower()
                    for approved in approved_logos
                )

                if approved_match:
                    validation_results['approved_logos_found'].append(logo)
                else:
                    validation_results['unapproved_logos_found'].append(logo)
                    validation_results['issues'].append(f"Unapproved logo detected: {logo}")

            # Calculate compliance score
            total_logos = len(high_confidence_logos)
            approved_count = len(validation_results['approved_logos_found'])

            if total_logos > 0:
                validation_results['logo_compliance_score'] = approved_count / total_logos
            else:
                validation_results['logo_compliance_score'] = 1.0  # No logos detected = compliant

            return validation_results

        except Exception as e:
            logger.error("Logo validation failed", error=str(e))
            return {'logo_compliance_score': 0.0, 'error': str(e)}


class ComplianceAuditAgent(BaseAgent):
    """
    Brand compliance audit agent that validates content against brand guidelines
    Uses computer vision for logo detection and color analysis
    """

    def __init__(self):
        super().__init__("compliance_audit")
        self.brand_service = BrandGuidelinesService()
        self.color_analyzer = ColorAnalyzer()
        self.logo_detector = LogoDetector()

    async def initialize(self):
        """Initialize compliance audit agent"""
        await super().initialize()
        logger.info("Compliance Audit Agent initialized")

    async def execute(self, input_data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute brand compliance audit on generated content

        Args:
            input_data: Contains content to audit and audit parameters
            context: Contains brand guidelines and business context

        Returns:
            Audit results with compliance scores and recommendations
        """
        try:
            logger.info("Starting brand compliance audit")

            audit_results = {
                'overall_compliance_score': 0.0,
                'passed_checks': [],
                'failed_checks': [],
                'warnings': [],
                'recommendations': [],
                'detailed_results': {}
            }

            content = input_data.get('content', {})
            brand_guidelines = context.get('brand_guidelines', {})

            # Text content compliance check
            if content.get('text_content'):
                text_audit = await self._audit_text_content(
                    content['text_content'],
                    brand_guidelines
                )
                audit_results['detailed_results']['text_compliance'] = text_audit

            # Image compliance checks
            if content.get('image_urls'):
                for i, image_url in enumerate(content['image_urls']):
                    image_audit = await self._audit_image_content(
                        image_url,
                        brand_guidelines,
                        f"image_{i}"
                    )
                    audit_results['detailed_results'][f'image_{i}_compliance'] = image_audit

            # Video compliance checks (thumbnail analysis)
            if content.get('video_urls') and content.get('thumbnail_url'):
                video_audit = await self._audit_image_content(
                    content['thumbnail_url'],
                    brand_guidelines,
                    "video_thumbnail"
                )
                audit_results['detailed_results']['video_compliance'] = video_audit

            # Calculate overall compliance score
            audit_results['overall_compliance_score'] = self._calculate_overall_score(
                audit_results['detailed_results']
            )

            # Generate recommendations
            audit_results['recommendations'] = self._generate_recommendations(
                audit_results['detailed_results'],
                brand_guidelines
            )

            # Determine pass/fail status
            if audit_results['overall_compliance_score'] >= 0.9:
                audit_results['status'] = 'approved'
            elif audit_results['overall_compliance_score'] >= 0.7:
                audit_results['status'] = 'warning'
            else:
                audit_results['status'] = 'rejected'

            logger.info(
                "Brand compliance audit completed",
                score=audit_results['overall_compliance_score'],
                status=audit_results['status']
            )

            return {
                'status': 'success',
                'audit_results': audit_results,
                'compliance_score': audit_results['overall_compliance_score']
            }

        except Exception as e:
            logger.error("Brand compliance audit failed", error=str(e))
            return {
                'status': 'error',
                'error': str(e),
                'audit_results': None,
                'compliance_score': 0.0
            }

    async def _audit_text_content(
        self,
        text_content: str,
        brand_guidelines: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Audit text content for brand compliance"""
        try:
            text_audit = {
                'tone_compliance': 0.0,
                'messaging_compliance': 0.0,
                'prohibited_terms_check': 0.0,
                'issues': [],
                'suggestions': []
            }

            # Check tone of voice compliance
            brand_tone = brand_guidelines.get('tone_of_voice', '')
            if brand_tone:
                tone_score = await self._check_tone_compliance(text_content, brand_tone)
                text_audit['tone_compliance'] = tone_score

            # Check messaging guidelines
            messaging_guidelines = brand_guidelines.get('messaging_guidelines', '')
            if messaging_guidelines:
                messaging_score = await self._check_messaging_compliance(
                    text_content, messaging_guidelines
                )
                text_audit['messaging_compliance'] = messaging_score

            # Check for prohibited terms
            prohibited_terms = brand_guidelines.get('prohibited_terms', [])
            if prohibited_terms:
                prohibited_score, found_terms = self._check_prohibited_terms(
                    text_content, prohibited_terms
                )
                text_audit['prohibited_terms_check'] = prohibited_score

                if found_terms:
                    text_audit['issues'].append(f"Prohibited terms found: {', '.join(found_terms)}")

            return text_audit

        except Exception as e:
            logger.error("Text content audit failed", error=str(e))
            return {'error': str(e)}

    async def _audit_image_content(
        self,
        image_url: str,
        brand_guidelines: Dict[str, Any],
        content_id: str
    ) -> Dict[str, Any]:
        """Audit image content for brand compliance"""
        try:
            image_audit = {
                'color_compliance': 0.0,
                'logo_compliance': 0.0,
                'overall_score': 0.0,
                'issues': [],
                'suggestions': []
            }

            # Download and process image
            response = requests.get(image_url)
            image = Image.open(BytesIO(response.content))
            image_array = np.array(image.convert('RGB'))

            # Color compliance check
            if brand_guidelines.get('primary_colors') or brand_guidelines.get('secondary_colors'):
                brand_colors = []
                brand_colors.extend(brand_guidelines.get('primary_colors', []))
                brand_colors.extend(brand_guidelines.get('secondary_colors', []))

                dominant_colors = self.color_analyzer.extract_dominant_colors(image_array)
                color_results = self.color_analyzer.check_color_compliance(
                    dominant_colors, brand_colors
                )

                image_audit['color_compliance'] = color_results['compliance_score']
                image_audit['color_analysis'] = color_results

                if color_results['non_compliant_colors']:
                    image_audit['issues'].append(
                        f"Non-brand colors detected: {len(color_results['non_compliant_colors'])} colors"
                    )

            # Logo detection and validation
            logo_variants = brand_guidelines.get('logo_variants', [])
            if logo_variants:
                logo_detection = await self.logo_detector.detect_logos(image_url)

                if logo_detection.get('logos_detected'):
                    approved_logos = [variant.get('name', '') for variant in logo_variants]
                    logo_validation = self.logo_detector.validate_logo_usage(
                        logo_detection['logos_detected'],
                        approved_logos,
                        logo_detection['confidence_scores']
                    )

                    image_audit['logo_compliance'] = logo_validation['logo_compliance_score']
                    image_audit['logo_analysis'] = logo_validation

                    if logo_validation['unapproved_logos_found']:
                        image_audit['issues'].extend(logo_validation['issues'])
                else:
                    image_audit['logo_compliance'] = 1.0  # No logos detected = compliant

            # Calculate overall image score
            scores = [
                image_audit.get('color_compliance', 0.0),
                image_audit.get('logo_compliance', 0.0)
            ]
            image_audit['overall_score'] = sum(scores) / len([s for s in scores if s > 0])

            return image_audit

        except Exception as e:
            logger.error("Image content audit failed", error=str(e), content_id=content_id)
            return {'error': str(e)}

    async def _check_tone_compliance(self, text: str, brand_tone: str) -> float:
        """Check if text matches brand tone using LLM analysis"""
        try:
            # Use LLM to analyze tone compliance
            prompt = f"""
            Analyze the following text for tone compliance with the brand guidelines.

            Brand Tone Guidelines: {brand_tone}

            Text to analyze: {text}

            Rate the tone compliance on a scale of 0.0 to 1.0, where:
            - 1.0 = Perfect match with brand tone
            - 0.8-0.9 = Good match with minor variations
            - 0.6-0.7 = Acceptable with some issues
            - 0.4-0.5 = Poor match with significant issues
            - 0.0-0.3 = Does not match brand tone at all

            Return only the numeric score.
            """

            response = await self.llm.ainvoke(prompt)

            # Extract numeric score from response
            score_text = response.content.strip()
            try:
                score = float(score_text)
                return max(0.0, min(1.0, score))  # Ensure score is between 0 and 1
            except ValueError:
                logger.warning("Could not parse tone compliance score", response=score_text)
                return 0.5  # Default score if parsing fails

        except Exception as e:
            logger.error("Tone compliance check failed", error=str(e))
            return 0.5

    async def _check_messaging_compliance(self, text: str, messaging_guidelines: str) -> float:
        """Check if text aligns with messaging guidelines"""
        try:
            prompt = f"""
            Evaluate how well the following text aligns with the brand messaging guidelines.

            Messaging Guidelines: {messaging_guidelines}

            Text to evaluate: {text}

            Rate the messaging compliance on a scale of 0.0 to 1.0, considering:
            - Key message alignment
            - Value proposition consistency
            - Brand positioning accuracy

            Return only the numeric score.
            """

            response = await self.llm.ainvoke(prompt)

            score_text = response.content.strip()
            try:
                score = float(score_text)
                return max(0.0, min(1.0, score))
            except ValueError:
                logger.warning("Could not parse messaging compliance score", response=score_text)
                return 0.5

        except Exception as e:
            logger.error("Messaging compliance check failed", error=str(e))
            return 0.5

    def _check_prohibited_terms(self, text: str, prohibited_terms: List[str]) -> Tuple[float, List[str]]:
        """Check for prohibited terms in text"""
        text_lower = text.lower()
        found_terms = []

        for term in prohibited_terms:
            if term.lower() in text_lower:
                found_terms.append(term)

        # Calculate score based on found terms
        if not found_terms:
            return 1.0, []
        else:
            # Penalty based on number of prohibited terms found
            penalty = min(len(found_terms) * 0.3, 1.0)
            return max(0.0, 1.0 - penalty), found_terms

    def _calculate_overall_score(self, detailed_results: Dict[str, Any]) -> float:
        """Calculate overall compliance score from detailed results"""
        all_scores = []

        for result_key, result_data in detailed_results.items():
            if isinstance(result_data, dict):
                if 'overall_score' in result_data:
                    all_scores.append(result_data['overall_score'])
                elif 'tone_compliance' in result_data:
                    # Text compliance - average of all checks
                    text_scores = [
                        result_data.get('tone_compliance', 0.0),
                        result_data.get('messaging_compliance', 0.0),
                        result_data.get('prohibited_terms_check', 0.0)
                    ]
                    text_avg = sum(s for s in text_scores if s > 0) / len([s for s in text_scores if s > 0])
                    all_scores.append(text_avg)

        if all_scores:
            return sum(all_scores) / len(all_scores)
        else:
            return 0.0

    def _generate_recommendations(
        self,
        detailed_results: Dict[str, Any],
        brand_guidelines: Dict[str, Any]
    ) -> List[str]:
        """Generate actionable recommendations based on audit results"""
        recommendations = []

        for result_key, result_data in detailed_results.items():
            if isinstance(result_data, dict) and result_data.get('issues'):
                for issue in result_data['issues']:
                    if "color" in issue.lower():
                        primary_colors = brand_guidelines.get('primary_colors', [])
                        if primary_colors:
                            color_names = [c.get('name', 'brand color') for c in primary_colors[:2]]
                            recommendations.append(
                                f"Use brand colors like {' and '.join(color_names)} to improve color compliance"
                            )

                    elif "logo" in issue.lower():
                        recommendations.append(
                            "Ensure only approved logo variants are used. Check logo usage guidelines."
                        )

                    elif "prohibited" in issue.lower():
                        recommendations.append(
                            "Remove prohibited terms and replace with brand-approved alternatives"
                        )

                    elif "tone" in issue.lower():
                        brand_tone = brand_guidelines.get('tone_of_voice', '')
                        if brand_tone:
                            recommendations.append(
                                f"Adjust content tone to match brand voice: {brand_tone[:100]}..."
                            )

        return list(set(recommendations))  # Remove duplicates