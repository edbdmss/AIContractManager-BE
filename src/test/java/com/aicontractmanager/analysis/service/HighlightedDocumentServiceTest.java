package com.aicontractmanager.analysis.service;

import com.aicontractmanager.analysis.dto.AiAnalysisResponse;
import com.aicontractmanager.analysis.repository.AiAnalysisRepository;
import com.aicontractmanager.contract.service.ContractService;
import com.aicontractmanager.document.domain.Document;
import com.aicontractmanager.document.service.DocumentService;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.mock.http.client.MockClientHttpResponse;
import org.springframework.web.client.RestClient;
import org.springframework.web.server.ResponseStatusException;

import java.nio.charset.StandardCharsets;
import java.time.OffsetDateTime;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class HighlightedDocumentServiceTest {
    private final UUID user = UUID.randomUUID();
    private final UUID contract = UUID.randomUUID();
    private final UUID document = UUID.randomUUID();
    private final UUID analysis = UUID.randomUUID();
    private final UUID remote = UUID.randomUUID();
    private ContractService contracts;
    private DocumentService documents;
    private AiAnalysisRepository repository;
    private HighlightedDocumentService service;
    private final AtomicReference<String> requestedPath = new AtomicReference<>();
    private final AtomicInteger requests = new AtomicInteger();
    private HttpStatus remoteStatus = HttpStatus.OK;
    private MediaType remoteType = MediaType.APPLICATION_PDF;
    private byte[] remoteBody = "%PDF-1.7\ntest".getBytes(StandardCharsets.US_ASCII);

    @BeforeEach
    void setUp() throws Exception {
        contracts = mock(ContractService.class);
        documents = mock(DocumentService.class);
        repository = mock(AiAnalysisRepository.class);
        var analyses = new AiAnalysisService(contracts, documents, repository,
                RestClient.builder(), true, "http://ai.test", "/analyze");
        var builder = RestClient.builder().requestInterceptor((request, body, execution) -> {
            requestedPath.set(request.getURI().toString());
            requests.incrementAndGet();
            var response = new MockClientHttpResponse(remoteBody, remoteStatus);
            response.getHeaders().setContentType(remoteType);
            return response;
        });
        service = new HighlightedDocumentService(contracts, documents, analyses, repository, builder, "http://ai.test");
        when(documents.get(user, contract, document)).thenReturn(new Document(document, contract,
                "CONTRACT", "계약서.pdf", "source.pdf", "application/pdf", 100, "checksum", true, OffsetDateTime.now()));
        when(repository.find(analysis)).thenReturn(result(document, remote.toString(), "COMPLETED"));
    }

    private AiAnalysisResponse result(UUID documentId, String remoteId, String status) throws Exception {
        var json = new ObjectMapper().createObjectNode();
        json.put("analysisId", remoteId);
        json.putObject("highlight").put("highlightCount", 3)
                .put("highlightedPdfUrl", "https://untrusted.invalid/private");
        return new AiAnalysisResponse(analysis, documentId, status, json, OffsetDateTime.now());
    }

    private ResponseStatusException downloadFailure(int status) {
        var error = assertThrows(ResponseStatusException.class,
                () -> service.download(user, contract, document, analysis));
        assertEquals(status, error.getStatusCode().value());
        return error;
    }

    @Test
    void refusesOtherUsersBeforeQueryingOrContactingAi() {
        when(contracts.get(user, contract)).thenThrow(new ResponseStatusException(HttpStatus.NOT_FOUND));
        assertThrows(ResponseStatusException.class, () -> service.latest(user, contract));
        downloadFailure(404);
        verifyNoInteractions(repository);
        assertEquals(0, requests.get());
    }

    @Test
    void refusesDocumentFromAnotherContractBeforeContactingAi() {
        when(documents.get(user, contract, document)).thenThrow(new ResponseStatusException(HttpStatus.NOT_FOUND));
        downloadFailure(404);
        verify(repository, never()).find(any());
        assertEquals(0, requests.get());
    }

    @Test
    void refusesAnalysisFromAnotherDocument() throws Exception {
        when(repository.find(analysis)).thenReturn(result(UUID.randomUUID(), remote.toString(), "COMPLETED"));
        downloadFailure(404);
        assertEquals(0, requests.get());
    }

    @Test
    void missingAnalysisReturnsNotFound() {
        when(repository.find(analysis)).thenThrow(new EmptyResultDataAccessException(1));
        downloadFailure(404);
    }

    @Test
    void returnsNoMetadataForUnanalyzedOrLegacyContracts() throws Exception {
        when(repository.findLatestCompleted(contract)).thenReturn(Optional.empty());
        assertTrue(service.latest(user, contract).isEmpty());
        when(repository.findLatestCompleted(contract)).thenReturn(Optional.of(result(document, "", "COMPLETED")));
        assertTrue(service.latest(user, contract).isEmpty());
    }

    @Test
    void metadataUsesBackendIdsAndOriginalFilename() throws Exception {
        when(repository.findLatestCompleted(contract)).thenReturn(Optional.of(result(document, remote.toString(), "COMPLETED")));
        var value = service.latest(user, contract).orElseThrow();
        assertEquals("계약서.pdf", value.originalFilename());
        assertEquals(3, value.highlightCount());
        assertEquals("/contracts/" + contract + "/highlighted-document/" + document + "/" + analysis + "/pdf", value.downloadPath());
    }

    @Test
    void downloadsPdfUsingAiIdAndIgnoresUntrustedUrl() {
        assertArrayEquals(remoteBody, service.download(user, contract, document, analysis));
        assertEquals("http://ai.test/analyze/" + remote + "/highlighted-pdf", requestedPath.get());
    }

    @Test
    void invalidRemoteIdAndIncompleteAnalysisNeverContactAi() throws Exception {
        when(repository.find(analysis)).thenReturn(result(document, "http://untrusted.invalid", "COMPLETED"));
        downloadFailure(404);
        when(repository.find(analysis)).thenReturn(result(document, remote.toString(), "PROCESSING"));
        downloadFailure(404);
        assertEquals(0, requests.get());
    }

    @Test
    void missingPdfHasActionableNotFoundError() {
        remoteStatus = HttpStatus.NOT_FOUND;
        assertTrue(downloadFailure(404).getReason().contains("다시 분석"));
    }

    @Test
    void rejectsAiFailuresAndNonPdfBodies() {
        remoteStatus = HttpStatus.SERVICE_UNAVAILABLE;
        downloadFailure(502);
        remoteStatus = HttpStatus.OK;
        remoteType = MediaType.TEXT_HTML;
        downloadFailure(502);
        remoteType = MediaType.APPLICATION_PDF;
        remoteBody = "not a pdf".getBytes(StandardCharsets.US_ASCII);
        downloadFailure(502);
    }
}
