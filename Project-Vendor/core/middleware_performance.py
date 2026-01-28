"""
Performance monitoring middleware.
"""
import time
import logging
from django.utils.deprecation import MiddlewareMixin
from django.db import connection
from django.core.cache import cache

logger = logging.getLogger('performance')


class QueryCountMiddleware(MiddlewareMixin):
    """
    Middleware to log slow queries and query counts.
    """
    
    def process_request(self, request):
        """Reset query count at start of request."""
        request._query_count_start = len(connection.queries)
        request._query_time_start = time.time()
    
    def process_response(self, request, response):
        """Log query count and time at end of request."""
        if hasattr(request, '_query_count_start'):
            query_count = len(connection.queries) - request._query_count_start
            query_time = time.time() - request._query_time_start
            
            # Log slow requests (> 1 second) or high query count (> 50 queries)
            if query_time > 1.0 or query_count > 50:
                logger.warning(
                    f"Slow request: {request.path} - "
                    f"{query_count} queries in {query_time:.2f}s"
                )
            
            # Add headers for monitoring
            response['X-Query-Count'] = str(query_count)
            response['X-Query-Time'] = f"{query_time:.3f}"
        
        return response


class SlowQueryMiddleware(MiddlewareMixin):
    """
    Middleware to log slow database queries.
    """
    
    SLOW_QUERY_THRESHOLD = 0.5  # Log queries slower than 0.5 seconds
    
    def process_response(self, request, response):
        """Log slow queries."""
        if hasattr(request, '_query_count_start'):
            slow_queries = []
            for query in connection.queries[request._query_count_start:]:
                query_time = float(query.get('time', 0))
                if query_time > self.SLOW_QUERY_THRESHOLD:
                    slow_queries.append({
                        'sql': query.get('sql', '')[:200],  # Truncate for logging
                        'time': query_time
                    })
            
            if slow_queries:
                logger.warning(
                    f"Slow queries detected for {request.path}: "
                    f"{len(slow_queries)} queries over {self.SLOW_QUERY_THRESHOLD}s"
                )
                for query in slow_queries:
                    logger.warning(f"  Query took {query['time']:.3f}s: {query['sql']}")
        
        return response

