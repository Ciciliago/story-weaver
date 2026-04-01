class ContextManager:
    """Manage rolling context so the story stays coherent."""
    
    def __init__(self):
        self.context_history = []
        self.max_context_length = 2000
    
    def add_context(self, text):
        """Add a new context entry."""
        self.context_history.append(text)
        
        # Drop the oldest entry once the context grows too large.
        if len(''.join(self.context_history)) > self.max_context_length:
            self.context_history.pop(0)
    
    def get_context_for_generation(self):
        """
        Return the current context block used for generation.
        """
        return '\n'.join(self.context_history)
    
    def compress_old_history(self, history):
        """
        Compress older history into a short summary.
        """
        if len(history) > 10:
            # Keep the latest 5 entries and summarize the rest.
            old = history[:-5]
            new = history[-5:]
            
            summary = f"[Earlier events summary: {len(old)} turns covering several major adventures]"
            
            return [summary] + new
        
        return history


# Example usage.
if __name__ == '__main__':
    manager = ContextManager()
    
    manager.add_context("Turn 1: You entered the forest.")
    manager.add_context("Turn 2: You saw a wolf.")
    manager.add_context("Turn 3: You escaped safely.")
    
    print(manager.get_context_for_generation())
    