package com.aicontractmanager.payment;

import com.aicontractmanager.auth.dto.TokenRefreshResponse;
import com.aicontractmanager.auth.service.RefreshTokenService;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import java.util.UUID;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class PaymentBackgroundSessionControllerTest {
    @Test void requiresLoginAndIssuesAnIndependentSessionForTheAuthenticatedUser() throws Exception {
        var tokens = mock(RefreshTokenService.class);
        var mvc = MockMvcBuilders.standaloneSetup(new PaymentBackgroundSessionController(tokens)).build();
        var path = "/api/aicontract/payment-detections/background-session";
        mvc.perform(post(path)).andExpect(status().isUnauthorized());
        verifyNoInteractions(tokens);
        var user = UUID.randomUUID();
        when(tokens.issue(user)).thenReturn(new TokenRefreshResponse("access", "separate-refresh", "Bearer", 3600, 2592000));
        mvc.perform(post(path).principal(() -> user.toString())
                .contentType("application/json").content("{\"userId\":\"someone-else\"}"))
                .andExpect(status().isOk()).andExpect(content().contentTypeCompatibleWith("application/json")).andExpect(header().string("Cache-Control", "no-store"))
                .andExpect(jsonPath("$.refreshToken").value("separate-refresh"));
        verify(tokens).issue(user);
        verifyNoMoreInteractions(tokens);
    }
}
