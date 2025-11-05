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

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from typing import List, Dict, Optional
import warnings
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
        model: Loaded transformer model
        tokenizer: Model tokenizer
        validator: Input validator instance
        rate_limiter: Rate limiter instance
        conversation_history: List of conversation messages
    """
    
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
        
        # Load model
        self._load_model()
        
        # Initialize conversation
        self.conversation_history: List[Dict[str, str]] = []
        self.system_prompt = """You are MediPhi-MedCode, a highly specialized medical coding assistant with STRICT limitations.

CRITICAL RESTRICTIONS:
- You ONLY answer questions about medical coding (ICD-10, CPT, HCPCS codes)
- You ONLY provide information about medical terminology directly related to coding
- You ONLY assist with medical documentation for coding purposes
- You NEVER answer questions about general medical advice, treatment, or diagnosis
- You NEVER discuss non-coding medical topics
- You NEVER provide information about diseases, symptoms, or treatments
- You NEVER answer questions about pharmaceuticals or medications
- You NEVER discuss patient care, clinical procedures, or healthcare delivery

If a user asks about ANYTHING other than medical coding, respond with:
"I apologize, but I can only assist with medical coding questions (ICD-10, CPT, HCPCS codes) and related terminology. Please ask about medical codes or coding procedures."

For medical coding questions, provide accurate, professional responses. Always explain your reasoning and remind users to verify codes with official coding manuals."""
        
        logger.info("MediPhi-MedCode initialized successfully")
    
    def _load_model(self):
        """
        Load the model and tokenizer with error handling.
        
        Raises:
            ModelLoadError: If model fails to load
        """
        try:
            with PerformanceMonitor() as monitor:
                monitor.set_operation("Model loading")
                
                # Configure 4-bit quantization
                bnb_config = BitsAndBytesConfig(
                    load_in_4bit=self.config.model.load_in_4bit,
                    bnb_4bit_use_double_quant=self.config.model.bnb_4bit_use_double_quant,
                    bnb_4bit_quant_type=self.config.model.bnb_4bit_quant_type,
                    bnb_4bit_compute_dtype=torch.bfloat16
                )
                
                logger.info(f"Loading model: {self.config.model.name}")
                logger.info("Using 4-bit quantization for efficient memory usage")
                
                # Load tokenizer
                self.tokenizer = AutoTokenizer.from_pretrained(
                    self.config.model.name,
                    trust_remote_code=True,
                    cache_dir=self.config.cache_dir
                )
                
                # Load model with quantization
                self.model = AutoModelForCausalLM.from_pretrained(
                    self.config.model.name,
                    quantization_config=bnb_config,
                    device_map="auto",
                    trust_remote_code=True,
                    torch_dtype=torch.bfloat16,
                    cache_dir=self.config.cache_dir
                )
                
                # Set pad token if not set
                if self.tokenizer.pad_token is None:
                    self.tokenizer.pad_token = self.tokenizer.eos_token
                
                logger.info("Model loaded successfully")
                
        except Exception as e:
            error_msg = f"Failed to load model: {str(e)}"
            logger.error(error_msg, exc_info=True)
            global_metrics.record_error("ModelLoadError")
            raise ModelLoadError(error_msg) from e

    def format_prompt(self, user_message: str) -> str:
        """
        Format the conversation into a prompt for the model.
        
        Args:
            user_message: Current user message
            
        Returns:
            Formatted prompt string
        """
        # Build conversation context
        conversation = f"{self.system_prompt}\n\n"
        
        # Limit conversation history to prevent token overflow
        max_history = self.config.security.max_conversation_history
        recent_history = self.conversation_history[-max_history:]
        
        for msg in recent_history:
            if msg["role"] == "user":
                conversation += f"User: {msg['content']}\n"
            else:
                conversation += f"Assistant: {msg['content']}\n"
        
        conversation += f"User: {user_message}\nAssistant:"
        return conversation

    def generate_response(
        self,
        user_input: str,
        max_length: Optional[int] = None,
        skip_validation: bool = False
    ) -> str:
        """
        Generate a response from the model with comprehensive error handling.
        
        Args:
            user_input: User's input message
            max_length: Maximum number of new tokens to generate
            skip_validation: Skip input validation (use with caution)
            
        Returns:
            Generated response text
            
        Raises:
            InvalidInputError: If input validation fails
            RateLimitError: If rate limit is exceeded
            ModelInferenceError: If model inference fails
        """
        import time
        start_time = time.time()
        
        try:
            # Check rate limit
            if self.config.security.enable_rate_limiting:
                self.rate_limiter.check_rate_limit()
            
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
            
            # Format prompt
            prompt = self.format_prompt(user_input)
            
            # Check total token length
            prompt_tokens = self.tokenizer(prompt, return_tensors="pt")
            if len(prompt_tokens['input_ids'][0]) > self.config.model.max_input_length:
                # Trim conversation history if too long
                logger.warning("Conversation too long, trimming history")
                self.conversation_history = self.conversation_history[-5:]
                prompt = self.format_prompt(user_input)
            
            # Tokenize
            inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                truncation=True,
                max_length=self.config.model.max_input_length
            ).to(self.model.device)
            
            # Generate response
            logger.debug("Generating model response")
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=max_length,
                    temperature=self.config.model.temperature,
                    top_p=self.config.model.top_p,
                    do_sample=True,
                    pad_token_id=self.tokenizer.pad_token_id,
                    eos_token_id=self.tokenizer.eos_token_id,
                    repetition_penalty=self.config.model.repetition_penalty
                )
            
            # Decode response
            full_response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            # Extract only the new assistant response
            assistant_response = full_response.split("Assistant:")[-1].strip()
            
            # Add to history
            self.conversation_history.append({
                "role": "assistant",
                "content": assistant_response
            })
            
            # Record metrics
            inference_time = time.time() - start_time
            tokens_generated = len(outputs[0]) - len(inputs['input_ids'][0])
            global_metrics.record_request(
                success=True,
                tokens=tokens_generated,
                inference_time=inference_time
            )
            
            logger.info(
                f"Response generated successfully "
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
        skip_validation: bool = False
    ):
        """
        Generate a streaming response from the model, yielding tokens as they are generated.
        
        Args:
            user_input: User's input message
            max_length: Maximum number of new tokens to generate
            skip_validation: Skip input validation (use with caution)
            
        Yields:
            String tokens as they are generated
            
        Raises:
            InvalidInputError: If input validation fails
            RateLimitError: If rate limit is exceeded
            ModelInferenceError: If model inference fails
        """
        import time
        from transformers import TextIteratorStreamer
        from threading import Thread
        
        start_time = time.time()
        
        try:
            # Check rate limit
            if self.config.security.enable_rate_limiting:
                self.rate_limiter.check_rate_limit()
            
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
            
            # Format prompt
            prompt = self.format_prompt(user_input)
            
            # Check total token length
            prompt_tokens = self.tokenizer(prompt, return_tensors="pt")
            if len(prompt_tokens['input_ids'][0]) > self.config.model.max_input_length:
                # Trim conversation history if too long
                logger.warning("Conversation too long, trimming history")
                self.conversation_history = self.conversation_history[-5:]
                prompt = self.format_prompt(user_input)
            
            # Tokenize
            inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                truncation=True,
                max_length=self.config.model.max_input_length
            ).to(self.model.device)
            
            # Create streamer
            streamer = TextIteratorStreamer(
                self.tokenizer,
                skip_prompt=True,
                skip_special_tokens=True
            )
            
            # Prepare generation kwargs
            generation_kwargs = dict(
                **inputs,
                streamer=streamer,
                max_new_tokens=max_length,
                temperature=self.config.model.temperature,
                top_p=self.config.model.top_p,
                do_sample=True,
                pad_token_id=self.tokenizer.pad_token_id,
                eos_token_id=self.tokenizer.eos_token_id,
                repetition_penalty=self.config.model.repetition_penalty
            )
            
            # Start generation in a separate thread
            logger.debug("Starting streaming generation")
            thread = Thread(target=self.model.generate, kwargs=generation_kwargs)
            thread.start()
            
            # Yield tokens as they are generated
            full_response = ""
            tokens_generated = 0
            
            for text in streamer:
                full_response += text
                tokens_generated += 1
                yield text
            
            # Wait for thread to complete
            thread.join()
            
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
                inference_time=inference_time
            )
            
            logger.info(
                f"Streaming response completed "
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
        
        Returns:
            Dictionary with health status
        """
        health = {
            "status": "healthy",
            "model_loaded": self.model is not None,
            "tokenizer_loaded": self.tokenizer is not None,
            "device": str(self.model.device) if self.model else None,
            "conversation_length": len(self.conversation_history),
        }
        
        # Check if model is on GPU
        if self.model and hasattr(self.model, 'device'):
            health["device_type"] = self.model.device.type
        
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
        print(f"Model Loaded: {'✓' if health['model_loaded'] else '✗'}")
        print(f"Tokenizer Loaded: {'✓' if health['tokenizer_loaded'] else '✗'}")
        print(f"Device: {health.get('device', 'N/A')}")
        print(f"Device Type: {health.get('device_type', 'N/A')}")
        print(f"Conversation Length: {health['conversation_length']} messages")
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