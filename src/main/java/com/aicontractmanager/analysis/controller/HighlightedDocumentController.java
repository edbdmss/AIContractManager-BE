package com.aicontractmanager.analysis.controller;

import com.aicontractmanager.analysis.dto.HighlightedDocumentResponse;
import com.aicontractmanager.analysis.service.HighlightedDocumentService;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.security.Principal;
import java.util.UUID;

@RestController
@RequestMapping("/api/aicontract/contracts/{contractId}/highlighted-document")
public class HighlightedDocumentController {
    private final HighlightedDocumentService service;

    public HighlightedDocumentController(HighlightedDocumentService service) {
        this.service = service;
    }

    @GetMapping(produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<HighlightedDocumentResponse> latest(Principal principal, @PathVariable UUID contractId) {
        return service.latest(UUID.fromString(principal.getName()), contractId)
                .map(value -> ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(value))
                .orElseGet(() -> ResponseEntity.noContent().cacheControl(CacheControl.noStore()).build());
    }

    @GetMapping("/{documentId}/{analysisId}/pdf")
    public ResponseEntity<byte[]> download(Principal principal, @PathVariable UUID contractId,
            @PathVariable UUID documentId, @PathVariable UUID analysisId) {
        byte[] pdf = service.download(UUID.fromString(principal.getName()), contractId, documentId, analysisId);
        return ResponseEntity.ok().contentType(MediaType.APPLICATION_PDF)
                .cacheControl(CacheControl.noStore())
                .header(HttpHeaders.CONTENT_DISPOSITION, "inline; filename=\"highlighted-contract.pdf\"")
                .header("X-Content-Type-Options", "nosniff")
                .contentLength(pdf.length).body(pdf);
    }
}
