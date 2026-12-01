package com.aicontractmanager.auth.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;

class NaverOAuthProviderClientTest {
    private final ObjectMapper mapper = new ObjectMapper();
    @Test void acceptsValidToken() throws Exception {
        assertEquals("test-token", NaverOAuthProviderClient.requireAccessToken(
                mapper.readTree("{\"access_token\":\"test-token\"}")));
    }
    @Test void handlesProviderErrorWithoutExposingResponse() throws Exception {
        var response = mapper.readTree("{\"error\":\"invalid_request\",\"error_description\":\"no valid data in session\",\"access_token\":\"secret-value\"}");
        var error = assertThrows(ResponseStatusException.class,
                () -> NaverOAuthProviderClient.requireAccessToken(response));
        assertEquals(502, error.getStatusCode().value());
        assertFalse(error.getReason().contains("secret-value"));
    }
    @Test void rejectsNullMissingAndBlankToken() throws Exception {
        assertThrows(ResponseStatusException.class, () -> NaverOAuthProviderClient.requireAccessToken(null));
        for (String json : new String[]{"{}", "{\"access_token\":\" \"}"}) {
            var response = mapper.readTree(json);
            assertThrows(ResponseStatusException.class, () -> NaverOAuthProviderClient.requireAccessToken(response));
        }
    }
}
