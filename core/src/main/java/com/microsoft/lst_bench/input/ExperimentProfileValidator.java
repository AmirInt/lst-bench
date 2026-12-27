/*
 * Copyright (c) Microsoft Corporation.
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */
package com.microsoft.lst_bench.input;

import com.microsoft.lst_bench.input.config.ExperimentConfig;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * Fail-fast validation for Trino experiment profile combinations (table format × catalog/metastore
 * × write mode). Rejects known-illegal pairs (e.g. Delta on REST catalogs) and profiles marked
 * BLOCKED in metadata.
 */
public final class ExperimentProfileValidator {

  private static final Set<String> DELTA_ALLOWED_METASTORES = Set.of("file", "hive", "hms", "glue");
  private static final Set<String> DELTA_FORBIDDEN_METASTORES =
      Set.of("polaris", "unity", "unity_catalog", "uc", "nessie", "lakekeeper");
  private static final Set<String> ICEBERG_ALLOWED_METASTORES =
      Set.of(
          "hive",
          "hms",
          "glue",
          "polaris",
          "unity",
          "unity_catalog",
          "uc",
          "nessie",
          "lakekeeper",
          "rest");
  private static final Set<String> WRITE_MODES = Set.of("cow", "mor");

  private ExperimentProfileValidator() {}

  public static void validate(ExperimentConfig experimentConfig) {
    Map<String, String> metadata = experimentConfig.getMetadata();
    Map<String, Object> params = experimentConfig.getParameterValues();

    String status = meta(metadata, "status");
    if (status != null && status.equalsIgnoreCase("BLOCKED")) {
      throw new IllegalArgumentException(
          "Experiment '"
              + experimentConfig.getId()
              + "' is marked BLOCKED in metadata; fix catalog/infra prerequisites before running.");
    }

    String tableFormat =
        firstNonBlank(meta(metadata, "table_format"), param(params, "table_format"));
    String catalogType =
        firstNonBlank(
            meta(metadata, "catalog_type"),
            meta(metadata, "metastore"),
            param(params, "catalog_type"),
            param(params, "metastore"));
    String writeMode =
        firstNonBlank(meta(metadata, "write_mode"), meta(metadata, "mode"), param(params, "mode"));
    String catalogName = param(params, "catalog");

    if (tableFormat == null) {
      // Legacy/sample configs without format metadata are allowed through.
      return;
    }

    tableFormat = normalize(tableFormat);
    if (writeMode != null) {
      writeMode = normalize(writeMode);
      if (!WRITE_MODES.contains(writeMode)) {
        throw new IllegalArgumentException(
            "Unsupported write_mode/mode '"
                + writeMode
                + "' for experiment '"
                + experimentConfig.getId()
                + "'; expected cow or mor.");
      }
    }

    if (catalogType != null) {
      catalogType = normalize(catalogType);
    } else if (catalogName != null) {
      // Infer catalog type from catalog name when metastore metadata is absent.
      catalogType = normalize(catalogName);
    }

    switch (tableFormat) {
      case "delta":
        validateDelta(experimentConfig.getId(), catalogType, catalogName);
        break;
      case "iceberg":
        validateIceberg(experimentConfig.getId(), catalogType, catalogName);
        break;
      case "hudi":
        // Existing Hudi samples remain valid; no new Trino484 contract yet.
        break;
      default:
        throw new IllegalArgumentException(
            "Unsupported table_format '"
                + tableFormat
                + "' for experiment '"
                + experimentConfig.getId()
                + "'.");
    }
  }

  private static void validateDelta(String id, String catalogType, String catalogName) {
    String inferred =
        catalogType != null ? catalogType : (catalogName != null ? normalize(catalogName) : null);
    if (inferred == null) {
      throw new IllegalArgumentException(
          "Delta experiment '"
              + id
              + "' requires metadata.metastore/catalog_type (file|hive|glue).");
    }
    if (DELTA_FORBIDDEN_METASTORES.contains(inferred)
        || (catalogName != null && DELTA_FORBIDDEN_METASTORES.contains(normalize(catalogName)))) {
      throw new IllegalArgumentException(
          "NOT SUPPORTED: Delta on REST/catalog '"
              + inferred
              + "' for experiment '"
              + id
              + "'. Use file/hive/glue metastore only; do not emulate via Polaris/UC/Nessie/Lakekeeper.");
    }
    // Catalog JDBC name is often just "delta"; require explicit metastore/catalog_type metadata.
    if (catalogType == null) {
      throw new IllegalArgumentException(
          "Delta experiment '"
              + id
              + "' must set metadata.metastore or metadata.catalog_type to file|hive|glue.");
    }
    if (!DELTA_ALLOWED_METASTORES.contains(catalogType)) {
      throw new IllegalArgumentException(
          "Unsupported Delta metastore '"
              + catalogType
              + "' for experiment '"
              + id
              + "'; allowed: file, hive, glue.");
    }
  }

  private static void validateIceberg(String id, String catalogType, String catalogName) {
    String type = catalogType != null ? catalogType : catalogName;
    if (type == null) {
      throw new IllegalArgumentException(
          "Iceberg experiment '"
              + id
              + "' requires metadata.metastore/catalog_type or parameter_values.catalog.");
    }
    if ("delta".equals(type) || "file".equals(type)) {
      throw new IllegalArgumentException(
          "NOT SUPPORTED: Iceberg with metastore/catalog '"
              + type
              + "' for experiment '"
              + id
              + "'.");
    }
    if (catalogType != null && !ICEBERG_ALLOWED_METASTORES.contains(catalogType)) {
      throw new IllegalArgumentException(
          "Unsupported Iceberg metastore '"
              + catalogType
              + "' for experiment '"
              + id
              + "'; allowed: hive, glue, polaris, unity_catalog, nessie, lakekeeper, rest.");
    }
  }

  private static String meta(Map<String, String> metadata, String key) {
    if (metadata == null || !metadata.containsKey(key) || metadata.get(key) == null) {
      return null;
    }
    String v = metadata.get(key).trim();
    return v.isEmpty() ? null : v;
  }

  private static String param(Map<String, Object> params, String key) {
    if (params == null || !params.containsKey(key) || params.get(key) == null) {
      return null;
    }
    String v = String.valueOf(params.get(key)).trim();
    return v.isEmpty() || "null".equals(v) ? null : v;
  }

  private static String firstNonBlank(String... values) {
    if (values == null) {
      return null;
    }
    for (String v : values) {
      if (v != null && !v.isBlank()) {
        return v;
      }
    }
    return null;
  }

  private static String normalize(String value) {
    return value.trim().toLowerCase(Locale.ROOT).replace('-', '_');
  }
}
