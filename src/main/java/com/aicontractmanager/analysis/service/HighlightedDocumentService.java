package com.aicontractmanager.analysis.service;

import com.aicontractmanager.analysis.dto.AiAnalysisResponse;
import com.aicontractmanager.analysis.dto.HighlightedDocumentResponse;
import com.aicontractmanager.analysis.repository.AiAnalysisRepository;
import com.aicontractmanager.contract.service.ContractService;
import com.aicontractmanager.document.service.DocumentService;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.server.ResponseStatusException;

import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Arrays;
import java.util.Optional;
import java.util.UUID;

@Service
public class HighlightedDocumentService {
    private static final int MAX_PDF_SIZE = 30 * 1024 * 1024;
    private final ContractService contracts;
    private final DocumentService documents;
    private final AiAnalysisService analyses;
    private final AiAnalysisRepository repository;
    private final RestClient ai;

    public HighlightedDocumentService(ContractService contracts, DocumentService documents,
            AiAnalysisService analyses, AiAnalysisRepository repository, RestClient.Builder builder,
            @Value("${app.ai.base-url:http://localhost:8000}") String baseUrl) {
        this.contracts = contracts;
        this.documents = documents;
        this.analyses = analyses;
        this.repository = repository;
        var http = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(10)).build();
        var factory = new JdkClientHttpRequestFactory(http);
        factory.setReadTimeout(Duration.ofSeconds(60));
        this.ai = builder.requestFactory(factory).baseUrl(baseUrl).build();
    }

    public Optional<HighlightedDocumentResponse> latest(UUID userId, UUID contractId) {
        contracts.get(userId, contractId);
        return repository.findLatestCompleted(contractId)
                .filter(result -> aiAnalysisId(result).isPresent())
                .map(result -> {
                    var document = documents.get(userId, contractId, result.documentId());
                    int count = Math.max(0, result.result().path("highlight").path("highlightCount").asInt(0));
                    return new HighlightedDocumentResponse(document.id(), result.analysisId(),
                            document.originalFilename(), count,
                            "/contracts/" + contractId + "/highlighted-document/" + document.id()
                                    + "/" + result.analysisId() + "/pdf");
                });
    }

    public byte[] download(UUID userId, UUID contractId, UUID documentId, UUID analysisId) {
        AiAnalysisResponse analysis;
        try {
            // Validates ownership, the document's contract and the analysis's document before contacting AI.
            analysis = analyses.get(userId, contractId, documentId, analysisId);
        } catch (EmptyResultDataAccessException exception) {
            throw missing();
        }
        if (!"COMPLETED".equals(analysis.status())) throw missing();
        UUID remoteId = aiAnalysisId(analysis).orElseThrow(HighlightedDocumentService::missing);
        try {
            // Construct a fixed path from a UUID. Never follow a URL supplied in the analysis JSON.
            return ai.get().uri("/analyze/{id}/highlighted-pdf", remoteId)
                    .accept(MediaType.APPLICATION_PDF)
                    .exchange((request, response) -> {
                        if (response.getStatusCode().value() == 404) throw missing();
                        if (!response.getStatusCode().is2xxSuccessful()) throw unavailable();
                        MediaType type = response.getHeaders().getContentType();
                        if (type == null || !MediaType.APPLICATION_PDF.isCompatibleWith(type)) throw unavailable();
                        byte[] pdf = response.getBody().readNBytes(MAX_PDF_SIZE + 1);
                        if (pdf.length > MAX_PDF_SIZE || pdf.length < 5 ||
                                !Arrays.equals(Arrays.copyOf(pdf, 5), "%PDF-".getBytes(StandardCharsets.US_ASCII))) {
                            throw unavailable();
                        }
                        return pdf;
                    });
        } catch (RestClientException exception) {
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY,
                    "분석 원문을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.", exception);
        }
    }

    private Optional<UUID> aiAnalysisId(AiAnalysisResponse analysis) {
        if (analysis.result() == null) return Optional.empty();
        String id = analysis.result().path("analysisId").asText("");
        try {
            UUID value = UUID.fromString(id);
            return value.toString().equalsIgnoreCase(id) ? Optional.of(value) : Optional.empty();
        } catch (IllegalArgumentException exception) {
            return Optional.empty();
        }
    }

    private static ResponseStatusException missing() {
        return new ResponseStatusException(HttpStatus.NOT_FOUND,
                "분석 원문 PDF가 없습니다. 파일이 삭제된 경우 계약서를 다시 분석해 주세요.");
    }

    private static ResponseStatusException unavailable() {
        return new ResponseStatusException(HttpStatus.BAD_GATEWAY,
                "분석 원문을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.");
    }
}
