package com.aicontractmanager.auth.service;

import com.aicontractmanager.auth.dto.OAuthProvider;
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import java.util.Set;
import org.springframework.stereotype.Component;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;

@Component
public class NaverOAuthProviderClient implements OAuthProviderClient {

    private static final Logger log = LoggerFactory.getLogger(NaverOAuthProviderClient.class);
    private static final Set<String> ERRORS = Set.of("invalid_request", "invalid_client", "invalid_grant",
            "unauthorized_client", "unsupported_grant_type", "server_error", "access_denied");
    private final RestClient restClient;
    private final String clientId;
    private final String clientSecret;
    private final String tokenUri;
    private final String userInfoUri;

    public NaverOAuthProviderClient(
            RestClient.Builder restClientBuilder,
            @Value("${app.oauth2.naver.client-id}") String clientId,
            @Value("${app.oauth2.naver.client-secret}") String clientSecret,
            @Value("${app.oauth2.naver.token-uri}") String tokenUri,
            @Value("${app.oauth2.naver.user-info-uri}") String userInfoUri
    ) {
        this.restClient = restClientBuilder
                .requestFactory(new JdkClientHttpRequestFactory(
                        HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).build()))
                .build();
        this.clientId = clientId;
        this.clientSecret = clientSecret;
        this.tokenUri = tokenUri;
        this.userInfoUri = userInfoUri;
    }

    @Override
    public OAuthProvider provider() {
        return OAuthProvider.NAVER;
    }

    @Override
    public OAuthProfile getProfile(String code, String redirectUri, String state) {
        MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
        form.add("grant_type", "authorization_code");
        form.add("client_id", clientId);
        form.add("client_secret", clientSecret);
        form.add("code", code);
        form.add("state", state);

        JsonNode token = restClient.post()
                .uri(tokenUri)
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body(form)
                .retrieve()
                .body(JsonNode.class);

        String accessToken = requireAccessToken(token, code, state, clientId, clientSecret);

        JsonNode profile = restClient.get()
                .uri(userInfoUri)
                .headers(headers -> headers.setBearerAuth(accessToken))
                .retrieve()
                .body(JsonNode.class)
                .path("response");

        return new OAuthProfile(
                profile.path("id").asText(null),
                profile.path("email").asText(null),
                firstNonBlank(profile.path("name").asText(null), profile.path("nickname").asText(null))
        );
    }

    static String requireAccessToken(JsonNode token, String... sensitiveValues) {
        String accessToken = token == null ? null : token.path("access_token").asText(null);
        if (token != null && !token.hasNonNull("error") && accessToken != null && !accessToken.isBlank()) {
            return accessToken;
        }
        String rawError = token == null ? "" : token.path("error").asText("");
        String error = ERRORS.contains(rawError) ? rawError : "unrecognized_response";
        String description = token == null ? "" : token.path("error_description").asText("");
        // Never log the raw provider response: it can contain credentials or tokens.
        String reason = switch (description.toLowerCase(java.util.Locale.ROOT)) {
            case "no valid data in session" -> "NO_VALID_SESSION";
            case "client authentication failed" -> "CLIENT_AUTHENTICATION_FAILED";
            case "invalid client secret" -> "INVALID_CLIENT_SECRET";
            case "invalid code" -> "INVALID_CODE";
            default -> "UNCLASSIFIED";
        };
        String safeDescription = description;
        for (String value : sensitiveValues) {
            if (value != null && !value.isEmpty()) safeDescription = safeDescription.replace(value, "[redacted]");
        }
        for (String field : java.util.List.of("access_token", "refresh_token", "id_token")) {
            String value = token == null ? "" : token.path(field).asText("");
            if (!value.isEmpty()) safeDescription = safeDescription.replace(value, "[redacted]");
        }
        safeDescription = safeDescription.replaceAll("[A-Za-z0-9_~+./=-]{20,}", "[redacted]")
                .replaceAll("[\\r\\n\\t]", " ");
        if (safeDescription.length() > 200) safeDescription = safeDescription.substring(0, 200);
        log.warn("Naver token exchange rejected: error={}, reason={}, description={}", error, reason, safeDescription);
        throw new ResponseStatusException(HttpStatus.BAD_GATEWAY,
                "네이버 인증을 완료하지 못했어요. 로그인 화면에서 다시 시도해 주세요.");
    }

    private String firstNonBlank(String first, String second) {
        return first != null && !first.isBlank() ? first : second;
    }
}
