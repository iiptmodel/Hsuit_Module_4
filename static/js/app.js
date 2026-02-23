// Medical UI JavaScript
class MediPhiUI {
    constructor() {
        this.apiBase = window.location.origin;
        this.initializeElements();
        this.bindEvents();
        this.checkHealth();
        this.addActivityItem('UI initialized');
    }

    initializeElements() {
        this.messageInput = document.getElementById('messageInput');
        this.sendBtn = document.getElementById('sendBtn');
        this.clearBtn = document.getElementById('clearBtn');
        this.healthBtn = document.getElementById('healthBtn');
        this.metricsBtn = document.getElementById('metricsBtn');
        this.umlBtn = document.getElementById('umlBtn');
        this.chatMessages = document.getElementById('chatMessages');
        this.statusDot = document.getElementById('statusDot');
        this.statusText = document.getElementById('statusText');
        this.activityLog = document.getElementById('activityLog');
    }

    bindEvents() {
        this.sendBtn.addEventListener('click', () => this.sendMessage());
        this.clearBtn.addEventListener('click', () => this.clearHistory());
        this.healthBtn.addEventListener('click', () => this.showHealth());
        this.metricsBtn.addEventListener('click', () => this.showMetrics());
        this.umlBtn.addEventListener('click', () => this.openUMLDiagrams());

        this.messageInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });
    }

    async checkHealth() {
        try {
            const response = await fetch(`${this.apiBase}/health`);
            const data = await response.json();

            if (response.ok && data.status === 'healthy') {
                this.updateStatus('healthy', 'System Healthy');
                this.addActivityItem('Health check passed');
            } else {
                this.updateStatus('error', 'System Error');
                this.addActivityItem('Health check failed');
            }
        } catch (error) {
            this.updateStatus('error', 'Connection Failed');
            this.addActivityItem('Failed to connect to API');
            console.error('Health check error:', error);
        }
    }

    updateStatus(status, text) {
        this.statusText.textContent = text;
        this.statusDot.className = `status-dot ${status}`;
    }

    async sendMessage() {
        const message = this.messageInput.value.trim();
        if (!message) return;

        this.addUserMessage(message);
        this.messageInput.value = '';
        this.setSendingState(true);

        // Create a message element for the streaming response
        const botMessageDiv = this.createStreamingMessageElement();
        this.chatMessages.appendChild(botMessageDiv);
        const textDiv = botMessageDiv.querySelector('.message-text');

        try {
            const response = await fetch(`${this.apiBase}/generate_stream`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ message })
            });

            if (!response.ok) {
                const data = await response.json();
                textDiv.innerHTML = `Error: ${data.error}`;
                this.addActivityItem('Error generating response');
                this.setSendingState(false);
                return;
            }

            // Read the stream
            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';
            let fullResponse = '';

            while (true) {
                const { done, value } = await reader.read();
                
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                
                // Process complete SSE messages
                const lines = buffer.split('\n\n');
                buffer = lines.pop(); // Keep incomplete message in buffer

                for (const line of lines) {
                    if (line.startsWith('data: ')) {
                        const data = JSON.parse(line.substring(6));
                        
                        if (data.error) {
                            textDiv.innerHTML = `Error: ${data.error}`;
                            this.addActivityItem('Error during streaming');
                            break;
                        }
                        
                        if (data.done) {
                            this.addActivityItem('Response completed');
                            break;
                        }
                        
                        if (data.token) {
                            fullResponse += data.token;
                            textDiv.innerHTML = this.formatMessage(fullResponse);
                            this.scrollToBottom();
                        }
                    }
                }
            }

            if (!fullResponse) {
                textDiv.innerHTML = 'Sorry, I encountered an error. Please try again.';
            }

        } catch (error) {
            textDiv.innerHTML = 'Sorry, I encountered an error. Please try again.';
            this.addActivityItem('Network error');
            console.error('Send message error:', error);
        }

        this.setSendingState(false);
        this.scrollToBottom();
    }

    async clearHistory() {
        try {
            const response = await fetch(`${this.apiBase}/clear`, {
                method: 'POST'
            });

            if (response.ok) {
                this.addActivityItem('History cleared');
                this.showNotification('Conversation history cleared', 'success');
            } else {
                this.showNotification('Failed to clear history', 'error');
            }
        } catch (error) {
            this.showNotification('Failed to clear history', 'error');
            console.error('Clear history error:', error);
        }
    }

    async showHealth() {
        try {
            const response = await fetch(`${this.apiBase}/health`);
            const data = await response.json();

            let message = `**System Health Status**\n\n`;
            message += `Status: ${data.status}\n`;

            if (data.details) {
                message += `Model: ${data.details.model_loaded ? 'OpenAI (Cloud)' : 'Disconnected'}\n`;
                message += `Uptime: ${data.details.uptime || 'N/A'}\n`;
                
                if (data.details.icd_version) {
                    message += `\n**Medical Standards:**\n`;
                    message += `• ${data.details.icd_version}\n`;
                    message += `• ${data.details.cpt_version}\n`;
                }
                
                if (data.details.phi_protection_enabled) {
                    message += `\n**Security:**\n`;
                    message += `• PHI Protection: Active\n`;
                    message += `• Rate Limiting: ${data.details.rate_limiter_active ? 'Active' : 'Inactive'}\n`;
                }
            }

            this.addBotMessage(message);
            this.addActivityItem('Health status displayed');
        } catch (error) {
            this.addBotMessage('Unable to retrieve health information.');
            console.error('Health display error:', error);
        }
    }

    async showMetrics() {
        try {
            const response = await fetch(`${this.apiBase}/metrics`);
            const data = await response.json();

            let message = `**System Metrics**\n\n`;
            message += `Total Requests: ${data.total_requests || 0}\n`;
            message += `Successful Responses: ${data.successful_responses || 0}\n`;
            message += `Error Responses: ${data.error_responses || 0}\n`;
            message += `Average Response Time: ${data.avg_response_time || 'N/A'}ms\n`;

            if (data.recent_queries && data.recent_queries.length > 0) {
                message += `\n**Recent Queries:**\n`;
                data.recent_queries.slice(-3).forEach(query => {
                    message += `• ${query.substring(0, 50)}${query.length > 50 ? '...' : ''}\n`;
                });
            }

            this.addBotMessage(message);
            this.addActivityItem('Metrics displayed');
        } catch (error) {
            this.addBotMessage('Unable to retrieve metrics information.');
            console.error('Metrics display error:', error);
        }
    }

    addUserMessage(text) {
        const messageDiv = this.createMessageElement(text, 'user-message');
        this.chatMessages.appendChild(messageDiv);
    }

    addBotMessage(text) {
        const messageDiv = this.createMessageElement(text, 'bot-message');
        this.chatMessages.appendChild(messageDiv);
    }

    createMessageElement(text, className) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${className}`;

        const avatarDiv = document.createElement('div');
        avatarDiv.className = 'message-avatar';

        const icon = document.createElement('i');
        icon.className = className === 'user-message' ? 'fas fa-user' : 'fas fa-robot';
        avatarDiv.appendChild(icon);

        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';

        const textDiv = document.createElement('div');
        textDiv.className = 'message-text';
        textDiv.innerHTML = this.formatMessage(text);

        contentDiv.appendChild(textDiv);
        messageDiv.appendChild(avatarDiv);
        messageDiv.appendChild(contentDiv);

        return messageDiv;
    }

    createStreamingMessageElement() {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message bot-message';

        const avatarDiv = document.createElement('div');
        avatarDiv.className = 'message-avatar';

        const icon = document.createElement('i');
        icon.className = 'fas fa-robot';
        avatarDiv.appendChild(icon);

        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';

        const textDiv = document.createElement('div');
        textDiv.className = 'message-text';
        textDiv.innerHTML = '<span class="typing-indicator">●</span>';

        contentDiv.appendChild(textDiv);
        messageDiv.appendChild(avatarDiv);
        messageDiv.appendChild(contentDiv);

        return messageDiv;
    }

    formatMessage(text) {
        // Use marked.js for proper markdown rendering if available
        if (typeof marked !== 'undefined') {
            // Configure marked options
            marked.setOptions({
                breaks: true,
                gfm: true,
                headerIds: false,
                mangle: false
            });
            return marked.parse(text);
        }
        
        // Fallback to basic formatting if marked.js not loaded
        let formatted = text;
        
        // Headers
        formatted = formatted.replace(/^### (.*$)/gim, '<h3>$1</h3>');
        formatted = formatted.replace(/^## (.*$)/gim, '<h2>$1</h2>');
        formatted = formatted.replace(/^# (.*$)/gim, '<h1>$1</h1>');
        
        // Bold
        formatted = formatted.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
        formatted = formatted.replace(/__(.*?)__/g, '<strong>$1</strong>');
        
        // Italic
        formatted = formatted.replace(/\*(.*?)\*/g, '<em>$1</em>');
        formatted = formatted.replace(/_(.*?)_/g, '<em>$1</em>');
        
        // Code blocks
        formatted = formatted.replace(/```(.*?)```/gs, '<pre><code>$1</code></pre>');
        
        // Inline code
        formatted = formatted.replace(/`([^`]+)`/g, '<code>$1</code>');
        
        // Lists
        formatted = formatted.replace(/^\* (.*$)/gim, '<li>$1</li>');
        formatted = formatted.replace(/^- (.*$)/gim, '<li>$1</li>');
        formatted = formatted.replace(/^\d+\. (.*$)/gim, '<li>$1</li>');
        
        // Wrap consecutive list items in ul
        formatted = formatted.replace(/(<li>.*<\/li>\n?)+/g, '<ul>$&</ul>');
        
        // Line breaks
        formatted = formatted.replace(/\n\n/g, '</p><p>');
        formatted = formatted.replace(/\n/g, '<br>');
        formatted = '<p>' + formatted + '</p>';
        
        return formatted;
    }

    openUMLDiagrams() {
        window.open('/static/uml_diagrams.html', '_blank');
        this.addActivityItem('Opened UML diagrams');
    }

    setSendingState(sending) {
        this.sendBtn.disabled = sending;
        if (sending) {
            this.sendBtn.innerHTML = '<div class="loading"></div>';
        } else {
            this.sendBtn.innerHTML = '<i class="fas fa-paper-plane"></i>';
        }
    }

    addActivityItem(text) {
        const itemDiv = document.createElement('div');
        itemDiv.className = 'activity-item';

        const timeSpan = document.createElement('span');
        timeSpan.textContent = new Date().toLocaleTimeString();
        timeSpan.style.marginRight = '8px';
        timeSpan.style.fontSize = '0.8rem';
        timeSpan.style.color = 'var(--text-secondary)';

        itemDiv.innerHTML = `<i class="fas fa-circle"></i> ${text}`;
        itemDiv.insertBefore(timeSpan, itemDiv.firstChild);

        // Keep only last 10 items
        while (this.activityLog.children.length >= 10) {
            this.activityLog.removeChild(this.activityLog.firstChild);
        }

        this.activityLog.appendChild(itemDiv);
    }

    showNotification(message, type) {
        // Simple notification - you could enhance this with a proper notification system
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.textContent = message;
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 12px 20px;
            border-radius: 6px;
            color: white;
            background: ${type === 'success' ? 'var(--success-color)' : 'var(--accent-color)'};
            z-index: 1000;
            animation: slideIn 0.3s ease-out;
        `;

        document.body.appendChild(notification);

        setTimeout(() => {
            notification.style.animation = 'slideOut 0.3s ease-in';
            setTimeout(() => document.body.removeChild(notification), 300);
        }, 3000);
    }

    scrollToBottom() {
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }
}

// Initialize the UI when the page loads
document.addEventListener('DOMContentLoaded', () => {
    new MediPhiUI();
});