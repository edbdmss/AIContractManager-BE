package com.aicontractmanager.analysis.dto;

import java.util.UUID;

public record HighlightedDocumentResponse(
        UUID documentId,
        UUID analysisId,
        String originalFilename,
        int highlightCount,
        String downloadPath
) {
}
