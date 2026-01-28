"""
Risk scoring service used by assessments and security scans.
"""
from typing import Dict, List


class ScoringService:
    """Service for calculating risk and compliance scores."""
    
    # Risk score weights
    CRITICAL_WEIGHT = 10
    HIGH_WEIGHT = 7
    MEDIUM_WEIGHT = 4
    LOW_WEIGHT = 1
    INFO_WEIGHT = 0
    
    @staticmethod
    def calculate_risk_score(findings: List[Dict]) -> float:
        """
        Calculate risk score from findings.
        
        Args:
            findings: List of findings with 'severity' field
            
        Returns:
            Risk score (0-100)
        """
        if not findings:
            return 0.0
        
        total_score = 0
        for finding in findings:
            severity = finding.get('severity', 'info').lower()
            
            if severity == 'critical':
                total_score += ScoringService.CRITICAL_WEIGHT
            elif severity == 'high':
                total_score += ScoringService.HIGH_WEIGHT
            elif severity == 'medium':
                total_score += ScoringService.MEDIUM_WEIGHT
            elif severity == 'low':
                total_score += ScoringService.LOW_WEIGHT
            # info severity adds 0
        
        # Normalize to 0-100 scale
        max_possible_score = len(findings) * ScoringService.CRITICAL_WEIGHT
        if max_possible_score == 0:
            return 0.0
        
        risk_score = (total_score / max_possible_score) * 100
        return min(100.0, max(0.0, risk_score))
    
    @staticmethod
    def get_risk_level(risk_score: float) -> str:
        """
        Get risk level based on risk score.
        
        Args:
            risk_score: Risk score (0-100)
            
        Returns:
            Risk level: 'low', 'medium', 'high', or 'critical'
        """
        if risk_score <= 25:
            return 'low'
        elif risk_score <= 50:
            return 'medium'
        elif risk_score <= 75:
            return 'high'
        else:
            return 'critical'
    
    @staticmethod
    def calculate_compliance_score(responses: List[Dict]) -> float:
        """
        Calculate compliance score from questionnaire responses.
        
        Args:
            responses: List of responses with 'answer' field
            
        Returns:
            Compliance score (0-100)
        """
        if not responses:
            return 0.0
        
        total_questions = len(responses)
        compliant_count = 0
        
        for response in responses:
            answer = response.get('answer', '').lower()
            
            # Count as compliant if answer is 'yes' or 'partial'
            if answer in ['yes', 'partial']:
                compliant_count += 1
            elif answer == 'partial':
                compliant_count += 0.5
        
        if total_questions == 0:
            return 0.0
        
        compliance_score = (compliant_count / total_questions) * 100
        return min(100.0, max(0.0, compliance_score))

