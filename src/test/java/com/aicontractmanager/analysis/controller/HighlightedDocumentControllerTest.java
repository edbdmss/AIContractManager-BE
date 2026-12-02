package com.aicontractmanager.analysis.controller;

import com.aicontractmanager.analysis.dto.HighlightedDocumentResponse;
import com.aicontractmanager.analysis.service.HighlightedDocumentService;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.util.Optional;
import java.util.UUID;

import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class HighlightedDocumentControllerTest {
    @Test
    void returnsPdfWithPrivateCachePolicyAndNoContentForMissingMetadata() throws Exception {
        var user = UUID.randomUUID();
        var contract = UUID.randomUUID();
        var document = UUID.randomUUID();
        var analysis = UUID.randomUUID();
        var service = mock(HighlightedDocumentService.class);
        var mvc = MockMvcBuilders.standaloneSetup(new HighlightedDocumentController(service)).build();
        var base = "/api/aicontract/contracts/" + contract + "/highlighted-document";
        when(service.latest(user, contract)).thenReturn(Optional.empty());
        mvc.perform(get(base).principal(() -> user.toString()))
                .andExpect(status().isNoContent()).andExpect(header().string("Cache-Control", "no-store"));
        when(service.latest(user, contract)).thenReturn(Optional.of(new HighlightedDocumentResponse(
                document, analysis, "contract.pdf", 1, "/download")));
        mvc.perform(get(base).principal(() -> user.toString()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.highlightCount").value(1));
        var pdf = "%PDF-1.7\ntest".getBytes(java.nio.charset.StandardCharsets.US_ASCII);
        when(service.download(user, contract, document, analysis)).thenReturn(pdf);
        mvc.perform(get(base + "/" + document + "/" + analysis + "/pdf").principal(() -> user.toString()))
                .andExpect(status().isOk()).andExpect(content().contentType("application/pdf"))
                .andExpect(header().string("Cache-Control", "no-store"))
                .andExpect(header().string("X-Content-Type-Options", "nosniff"))
                .andExpect(content().bytes(pdf));
    }
}
