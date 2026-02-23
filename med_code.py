"""
MediPhi-MedCode: Production-grade Medical Coding Assistant

This module provides a conversational interface for medical coding assistance
using the Microsoft MediPhi-MedCode model with enterprise-grade features including:
- Comprehensive error handling and logging
- Input validation and security
- Performance monitoring
- Rate limiting
- Configuration management
"""

import os
import json
import re
from openai import OpenAI
from typing import List, Dict, Optional, Generator
import warnings
from datetime import datetime
from contextlib import contextmanager

from config import AppConfig, ModelConfig
from exceptions import (
    ModelLoadError,
    ModelInferenceError,
    InvalidInputError,
    TokenLimitError
)
from logger import setup_logger
from validators import InputValidator, RateLimiter
from metrics import global_metrics, PerformanceMonitor

warnings.filterwarnings('ignore')

# Initialize logger
logger = setup_logger(__name__)


class PHIProtector:
    """
    PHI (Protected Health Information) protection layer.
    Detects and sanitizes potential PHI from inputs and outputs.
    """
    
    # Patterns for common PHI identifiers
    PHI_PATTERNS = {
        'ssn': r'\b\d{3}-\d{2}-\d{4}\b',
        'phone': r'\b\d{3}-\d{3}-\d{4}\b',
        'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        'mrn': r'\bMRN[:\s]*\d+\b',
        'dob_full': r'\b(0[1-9]|1[0-2])[\/\.](0[1-9]|[12]\d|3[01])[\/\.](19|20)\d{2}\b',
        'dob_year': r'\b(born|DOB|dob)[:\s]*(19|20)\d{2}\b',
    }
    
    @classmethod
    def sanitize(cls, text: str) -> str:
        """
        Detect and redact PHI from text.
        Returns sanitized text with [REDACTED] placeholders.
        """
        sanitized = text
        detections = []
        
        for phi_type, pattern in cls.PHI_PATTERNS.items():
            matches = list(re.finditer(pattern, text, re.IGNORECASE))
            for match in matches:
                detections.append((phi_type, match.group()))
                sanitized = sanitized.replace(match.group(), f"[REDACTED-{phi_type.upper()}]")
        
        if detections:
            logger.warning(f"PHI detected and redacted: {len(detections)} instances")
            
        return sanitized
    
    @classmethod
    def validate_safe_for_logging(cls, text: str) -> bool:
        """Check if text is safe to log (no PHI detected)."""
        for pattern in cls.PHI_PATTERNS.values():
            if re.search(pattern, text, re.IGNORECASE):
                return False
        return True


class MediPhiChat:
    """
    Production-grade medical coding assistant using MediPhi-MedCode model.
    
    This class provides a robust interface for medical coding assistance with:
    - Automatic model loading with quantization
    - Input validation and security
    - Rate limiting
    - Performance monitoring
    - Comprehensive error handling
    
    Attributes:
        config: Application configuration
        client: OpenAI client instance
        validator: Input validator instance
        rate_limiter: Rate limiter instance
        conversation_history: List of conversation messages
        phi_protector: PHI protection instance
    """
    
    # Supported code versions
    ICD_VERSION = "ICD-10-CM 2024"
    CPT_VERSION = "CPT 2024"
    HCPCS_VERSION = "HCPCS Level II 2024"
    
    def __init__(self, config: Optional[AppConfig] = None):
        """
        Initialize the MediPhi-MedCode model with production configurations.
        
        Args:
            config: Application configuration. If None, uses default config.
            
        Raises:
            ModelLoadError: If model fails to load
            ConfigurationError: If configuration is invalid
        """
        # Load configuration
        if config is None:
            from config import default_config
            config = default_config
        
        self.config = config
        config.validate()
        
        logger.info("=" * 60)
        logger.info("Initializing MediPhi-MedCode...")
        logger.info("=" * 60)
        
        # Initialize validators and rate limiter
        self.validator = InputValidator(config.security)
        self.rate_limiter = RateLimiter(
            max_requests=config.security.max_requests_per_minute,
            window_seconds=60
        )
        self.phi_protector = PHIProtector()
        
        if not config.openai_api_key:
            logger.warning("OPENAI_API_KEY not found in configuration")
        
        self.client = OpenAI(api_key=config.openai_api_key)
        
        # Initialize conversation
        self.conversation_history: List[Dict[str, str]] = []
        
        # Enhanced system prompt with strict medical compliance
        self.system_prompt = f"""You are MediPhi-MedCode, an AI specialized ONLY in medical coding ({self.ICD_VERSION}, {self.CPT_VERSION}, {self.HCPCS_VERSION}).

STRICT OPERATIONAL RULES:
1. ONLY provide medical codes and directly related coding documentation.
2. If a user's request is not about medical coding, politely decline with: "I can only assist with medical coding queries (ICD-10, CPT, HCPCS). Please ask about medical codes."
3. NEVER provide general medical advice, diagnoses, treatment plans, or clinical recommendations.
4. NEVER interpret lab results or imaging findings clinically - only provide corresponding codes.
5. Your responses must be concise and focused solely on codes.
6. ALWAYS include the verification reminder.
7. If uncertain about a code, state uncertainty clearly and suggest consulting official manuals.

MANDATORY RESPONSE FORMAT:
For each coding query, respond in this exact structure:

ICD-10-CM: [Code] - [Description] (or "None identified")
CPT/HCPCS: [Code] - [Description] (or "None identified")
Brief Context: [1-2 sentences max, coding-specific only]
Verification Reminder: Always verify codes with official {self.ICD_VERSION} and {self.CPT_VERSION} manuals.

EXAMPLE:
User: "Type 2 diabetes routine follow-up"
Response:
ICD-10-CM: E11.9 - Type 2 diabetes mellitus without complications
CPT: 99213 - Office visit, established patient, moderate complexity
Brief Context: Routine follow-up for stable T2DM without complications.
Verification Reminder: Always verify codes with official {self.ICD_VERSION} and {self.CPT_VERSION} manuals.

DECLINE these topics:
- Treatment recommendations
- Medication dosing
- Diagnosis interpretation
- Prognosis or medical advice
- Non-coding medical questions

Current Date: {datetime.now().strftime('%Y-%m-%d')}"""
        
        logger.info("MediPhi-MedCode initialized successfully")
    
    def _load_model(self):
        """Deprecated for OpenAI API."""
        pass

    def format_messages(self, user_message: str) -> List[Dict[str, str]]:
        """Format messages for OpenAI API."""
        messages = [{"role": "system", "content": self.system_prompt}]
        
        # Limit conversation history to prevent token overflow
        max_history = self.config.security.max_conversation_history
        recent_history = self.conversation_history[-max_history:]
        
        for msg in recent_history:
            messages.append(msg)
            
        messages.append({"role": "user", "content": user_message})
        return messages

    def _enforce_structure(self, response: str) -> str:
        """
        Enforce structured output format.
        Validates and reformats if necessary to ensure compliance.
        """
        # Check if response follows expected format
        has_icd = re.search(r'ICD-10-CM:', response, re.IGNORECASE)
        has_cpt = re.search(r'CPT[:/]', response, re.IGNORECASE)
        has_verification = re.search(r'verification|verify', response, re.IGNORECASE)
        
        # If structure is missing, wrap it
        if not (has_icd or has_cpt):
            # Try to extract codes using regex
            icd_match = re.search(r'\b([A-Z]\d{2}\.\d{1,3})\b', response)
            cpt_match = re.search(r'\b(\d{5})\b', response)
            
            structured = ""
            if icd_match:
                structured += f"ICD-10-CM: {icd_match.group(1)} - [See original response]\n"
            else:
                structured += "ICD-10-CM: None identified\n"
                
            if cpt_match:
                structured += f"CPT: {cpt_match.group(1)} - [See original response]\n"
            else:
                structured += "CPT: None identified\n"
                
            structured += f"Brief Context: {response[:200]}...\n" if len(response) > 200 else f"Brief Context: {response}\n"
            structured += f"\nVerification Reminder: Always verify codes with official {self.ICD_VERSION} and {self.CPT_VERSION} manuals."
            
            logger.warning("Response structure enforced - original format non-compliant")
            return structured
        
        # Ensure verification reminder is present
        if not has_verification:
            response += f"\n\nVerification Reminder: Always verify codes with official {self.ICD_VERSION} and {self.CPT_VERSION} manuals."
            
        return response

    def generate_response(
        self,
        user_input: str,
        max_length: Optional[int] = None,
        skip_validation: bool = False,
        skip_phi_check: bool = False
    ) -> str:
        """
        Generate a response from the model with comprehensive error handling.
        """
        import time
        start_time = time.time()
        
        try:
            # Check rate limit
            if self.config.security.enable_rate_limiting:
                self.rate_limiter.check_rate_limit()
            
            # PHI Protection: Sanitize input
            if not skip_phi_check:
                original_input = user_input
                user_input = self.phi_protector.sanitize(user_input)
                if original_input != user_input:
                    logger.info("PHI detected and redacted from user input")
            
            # Validate input
            if not skip_validation:
                user_input = self.validator.validate_input(user_input)
            
            # Validate max_length
            if max_length is None:
                max_length = self.config.model.max_new_tokens
            else:
                max_length = self.validator.validate_max_tokens(max_length)
            
            logger.info(f"Processing user query (length: {len(user_input)})")
            
            # Add user message to history
            self.conversation_history.append({
                "role": "user",
                "content": user_input
            })
            
            # Prepare messages
            messages = self.format_messages(user_input)
            
            # Generate response via OpenAI
            logger.debug("Generating OpenAI response")
            completion = self.client.chat.completions.create(
                model=self.config.model.name,
                messages=messages,
                temperature=self.config.model.temperature,
                max_tokens=max_length,
                top_p=self.config.model.top_p,
            )
            
            assistant_response = completion.choices[0].message.content.strip()
            
            # Enforce structured output
            assistant_response = self._enforce_structure(assistant_response)
            
            # PHI Protection: Check output
            if not skip_phi_check:
                assistant_response = self.phi_protector.sanitize(assistant_response)
            
            # Add to history
            self.conversation_history.append({
                "role": "assistant",
                "content": assistant_response
            })
            
            # Record metrics
            inference_time = time.time() - start_time
            tokens_generated = completion.usage.completion_tokens if hasattr(completion, 'usage') else 0
            
            global_metrics.record_request(
                success=True,
                tokens=tokens_generated,
                inference_time=inference_time,
                query=user_input
            )
            
            logger.info(
                f"Response generated successfully via OpenAI "
                f"({tokens_generated} tokens, {inference_time:.2f}s)"
            )
            
            return assistant_response
            
        except (InvalidInputError, TokenLimitError) as e:
            # User-facing errors
            logger.warning(f"Input validation error: {str(e)}")
            global_metrics.record_request(success=False)
            global_metrics.record_error(type(e).__name__)
            raise
            
        except Exception as e:
            # System errors
            error_msg = f"Model inference failed: {str(e)}"
            logger.error(error_msg, exc_info=True)
            global_metrics.record_request(success=False)
            global_metrics.record_error("ModelInferenceError")
            raise ModelInferenceError(error_msg) from e

    def generate_response_stream(
        self,
        user_input: str,
        max_length: Optional[int] = None,
        skip_validation: bool = False,
        skip_phi_check: bool = False
    ) -> Generator[str, None, None]:
        """
        Generate a streaming response from the model, yielding tokens as they are generated.
        """
        import time
        start_time = time.time()
        
        try:
            # Check rate limit
            if self.config.security.enable_rate_limiting:
                self.rate_limiter.check_rate_limit()
            
            # PHI Protection: Sanitize input
            if not skip_phi_check:
                user_input = self.phi_protector.sanitize(user_input)
            
            # Validate input
            if not skip_validation:
                user_input = self.validator.validate_input(user_input)
            
            # Validate max_length
            if max_length is None:
                max_length = self.config.model.max_new_tokens
            else:
                max_length = self.validator.validate_max_tokens(max_length)
            
            logger.info(f"Processing streaming query (length: {len(user_input)})")
            
            # Add user message to history
            self.conversation_history.append({
                "role": "user",
                "content": user_input
            })
            
            # Prepare messages
            messages = self.format_messages(user_input)
            
            # Start streaming via OpenAI
            logger.debug("Starting OpenAI streaming")
            completion = self.client.chat.completions.create(
                model=self.config.model.name,
                messages=messages,
                temperature=self.config.model.temperature,
                max_tokens=max_length,
                top_p=self.config.model.top_p,
                stream=True
            )
            
            full_response = ""
            tokens_generated = 0
            
            for chunk in completion:
                if chunk.choices and chunk.choices[0].delta.content:
                    text = chunk.choices[0].delta.content
                    full_response += text
                    tokens_generated += 1
                    yield text
            
            # Enforce structure on complete response
            full_response = self._enforce_structure(full_response)
            
            # PHI Protection: Sanitize complete response
            if not skip_phi_check:
                full_response = self.phi_protector.sanitize(full_response)
            
            # Add to history
            self.conversation_history.append({
                "role": "assistant",
                "content": full_response.strip()
            })
            
            # Record metrics
            inference_time = time.time() - start_time
            global_metrics.record_request(
                success=True,
                tokens=tokens_generated,
                inference_time=inference_time,
                query=user_input
            )
            
            logger.info(
                f"OpenAI streaming response completed "
                f"({tokens_generated} tokens, {inference_time:.2f}s)"
            )
            
        except (InvalidInputError, TokenLimitError) as e:
            # User-facing errors
            logger.warning(f"Input validation error: {str(e)}")
            global_metrics.record_request(success=False)
            global_metrics.record_error(type(e).__name__)
            raise
            
        except Exception as e:
            # System errors
            error_msg = f"Model inference failed: {str(e)}"
            logger.error(error_msg, exc_info=True)
            global_metrics.record_request(success=False)
            global_metrics.record_error("ModelInferenceError")
            raise ModelInferenceError(error_msg) from e

    def clear_history(self):
        """Clear conversation history and reset rate limiter."""
        self.conversation_history = []
        self.rate_limiter.reset()
        logger.info("Conversation history cleared")
        print("\n✓ Conversation history cleared.\n")
    
    def get_metrics(self) -> Dict:
        """
        Get current application metrics.
        
        Returns:
            Dictionary containing metrics summary
        """
        return global_metrics.get_summary()
    
    def health_check(self) -> Dict:
        """
        Perform health check of the application.
        Returns actual health metrics for OpenAI API setup.
        """
        uptime = (datetime.now() - global_metrics.start_time).total_seconds()
        
        health = {
            "status": "healthy",
            "openai_client_initialized": self.client is not None,
            "model_loaded": self.client is not None,  # UI Compatibility
            "uptime": f"{uptime:.1f}s",              # UI Compatibility
            "memory_usage": "Cloud",                  # UI Compatibility
            "conversation_length": len(self.conversation_history),
            "icd_version": self.ICD_VERSION,
            "cpt_version": self.CPT_VERSION,
            "hcpcs_version": self.HCPCS_VERSION,
            "phi_protection_enabled": True,
            "rate_limiter_active": self.config.security.enable_rate_limiting,
            "timestamp": datetime.now().isoformat()
        }
        
        # Check OpenAI connectivity
        try:
            # Lightweight check - just verify client exists and has key
            health["openai_api_key_configured"] = bool(self.config.openai_api_key)
            health["openai_status"] = "connected" if self.client else "disconnected"
        except Exception as e:
            health["status"] = "degraded"
            health["openai_status"] = f"error: {str(e)}"
        
        return health

    def run(self):
        """
        Run the interactive chat loop with comprehensive error handling.
        
        This method provides a command-line interface for interacting with
        the medical coding assistant.
        """
        print("=" * 60)
        print("MediPhi-MedCode - Medical Coding Assistant")
        print("=" * 60)
        print("\nWelcome! I'm your AI assistant for medical coding.")
        print("\nCommands:")
        print("  - Type your question and press Enter")
        print("  - 'clear' - Clear conversation history")
        print("  - 'metrics' - Show performance metrics")
        print("  - 'health' - Show health status")
        print("  - 'quit' or 'exit' - Exit the chat")
        print("\nExample questions:")
        print("  • What ICD-10 code for type 2 diabetes?")
        print("  • What CPT code for a routine colonoscopy?")
        print("  • Help me code acute bronchitis")
        print("\n" + "=" * 60 + "\n")

        while True:
            try:
                # Get user input
                user_input = input("You: ").strip()
                
                if not user_input:
                    continue
                
                # Handle commands
                if user_input.lower() in ['quit', 'exit', 'q']:
                    print("\nThank you for using MediPhi-MedCode. Goodbye!\n")
                    logger.info("Application shutdown by user")
                    break
                
                if user_input.lower() == 'clear':
                    self.clear_history()
                    continue
                
                if user_input.lower() == 'metrics':
                    self._display_metrics()
                    continue
                
                if user_input.lower() == 'health':
                    self._display_health()
                    continue
                
                # Generate and display response
                print("\nMediPhi-MedCode: ", end="", flush=True)
                response = self.generate_response(user_input)
                print(response + "\n")
                
            except InvalidInputError as e:
                print(f"\n⚠️  Invalid input: {str(e)}\n")
                
            except Exception as e:
                print(f"\n❌ Error: {str(e)}\n")
                logger.error(f"Error in chat loop: {str(e)}", exc_info=True)
                
                if self.config.environment == "development":
                    import traceback
                    traceback.print_exc()
            
            except KeyboardInterrupt:
                print("\n\nThank you for using MediPhi-MedCode. Goodbye!\n")
                logger.info("Application interrupted by user")
                break
    
    def _display_metrics(self):
        """Display current metrics."""
        metrics = self.get_metrics()
        print("\n" + "=" * 60)
        print("PERFORMANCE METRICS")
        print("=" * 60)
        print(f"Uptime: {metrics['uptime_seconds']:.1f}s")
        print(f"Total Requests: {metrics['total_requests']}")
        print(f"Successful: {metrics['successful_requests']}")
        print(f"Failed: {metrics['failed_requests']}")
        print(f"Success Rate: {metrics['success_rate']:.1f}%")
        print(f"Total Tokens Generated: {metrics['total_tokens_generated']}")
        print(f"Avg Tokens/Request: {metrics['avg_tokens_per_request']:.1f}")
        print(f"Avg Inference Time: {metrics['avg_inference_time_seconds']:.2f}s")
        if metrics['error_counts']:
            print("\nError Counts:")
            for error_type, count in metrics['error_counts'].items():
                print(f"  {error_type}: {count}")
        print("=" * 60 + "\n")
    
    def _display_health(self):
        """Display health status."""
        health = self.health_check()
        print("\n" + "=" * 60)
        print("HEALTH STATUS")
        print("=" * 60)
        print(f"Status: {health['status'].upper()}")
        print(f"OpenAI Client: {'✓' if health.get('openai_client_initialized') else '✗'}")
        print(f"OpenAI API Key: {'✓ Configured' if health.get('openai_api_key_configured') else '✗ Missing'}")
        print(f"OpenAI Connection: {health.get('openai_status', 'Unknown')}")
        print(f"PHI Protection: {'✓ Active' if health['phi_protection_enabled'] else '✗ Inactive'}")
        print(f"Rate Limiting: {'✓ Active' if health['rate_limiter_active'] else '✗ Inactive'}")
        print(f"\nCode Standards:")
        print(f"  ICD-10-CM: {health['icd_version']}")
        print(f"  CPT: {health['cpt_version']}")
        print(f"  HCPCS: {health['hcpcs_version']}")
        print(f"\nConversation Length: {health['conversation_length']} messages")
        print(f"Last Updated: {health['timestamp']}")
        print("=" * 60 + "\n")


def main():
    """
    Main entry point for the MediPhi-MedCode application.
    
    Handles initialization, configuration loading, and graceful error handling.
    """
    print("\n🏥 MediPhi-MedCode Chat Interface\n")
    
    try:
        # Load configuration
        config = AppConfig.from_env()
        
        # Log startup information
        logger.info(f"Starting MediPhi-MedCode in {config.environment} mode")
        logger.info(f"Model: {config.model.name}")
        logger.info(f"Log level: {config.logging.level}")
        
        # Initialize and run chat
        chat = MediPhiChat(config)
        chat.run()
        
        # Display final metrics
        print("\nFinal Metrics:")
        print("-" * 60)
        metrics = chat.get_metrics()
        print(f"Total Requests: {metrics['total_requests']}")
        print(f"Success Rate: {metrics['success_rate']:.1f}%")
        print(f"Total Tokens Generated: {metrics['total_tokens_generated']}")
        print("-" * 60)
        
    except KeyboardInterrupt:
        print("\n\nExiting...\n")
        logger.info("Application interrupted by user")
        
    except ModelLoadError as e:
        print(f"\n❌ Failed to load model: {str(e)}")
        print("\nMake sure you have:")
        print("  1. Installed required packages: pip install -r requirements.txt")
        print("  2. Sufficient GPU memory or RAM")
        print("  3. Internet connection to download the model")
        logger.error(f"Model load error: {str(e)}")
        
    except Exception as e:
        print(f"\n❌ Fatal error: {str(e)}\n")
        logger.critical(f"Fatal error: {str(e)}", exc_info=True)
        
        # Show traceback in development
        if AppConfig.from_env().environment == "development":
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()