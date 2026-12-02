package com.aicontractmanager.payment;

import com.aicontractmanager.auth.dto.TokenRefreshResponse;
import com.aicontractmanager.auth.service.RefreshTokenService;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import java.security.Principal;
import java.util.UUID;

/** A separate refresh-token chain prevents background uploads from rotating the UI session. */
@RestController
@RequestMapping("/api/aicontract/payment-detections")
public class PaymentBackgroundSessionController {
    private final RefreshTokenService tokens;
    public PaymentBackgroundSessionController(RefreshTokenService tokens) { this.tokens = tokens; }

    @PostMapping(value = "/background-session", produces = "application/json")
    public ResponseEntity<TokenRefreshResponse> create(Principal principal) {
        if (principal == null) throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        return ResponseEntity.ok().cacheControl(CacheControl.noStore())
                .body(tokens.issue(UUID.fromString(principal.getName())));
    }
}
